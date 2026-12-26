import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import models


class Answer:
    def __init__(self, status_code, content="", finish="stop", wait=None):
        self.status_code, self.text = status_code, content
        self.headers = {"retry-after": str(wait)} if wait else {}
        self.body = {"choices": [{"finish_reason": finish, "message": {"content": content}}]}

    def json(self):
        return self.body


@pytest.fixture
def groq(monkeypatch):
    """Pretend to be Groq: hand out the queued answers and record the waiting instead of doing it."""
    clock, answers, sent = [1000.0], [], []
    monkeypatch.setenv("GROQ_API_KEY", "key")
    monkeypatch.setattr(models.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(models.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds))

    def post(url, headers, json, timeout):
        sent.append((clock[0], json))
        return answers.pop(0)

    monkeypatch.setattr(models.requests, "post", post)
    return answers, sent


def test_groq_stays_under_ten_requests_a_minute(groq):
    answers, sent = groq
    answers += [Answer(200, "ok") for _ in range(11)]
    ask = models.load_model("groq:openai/gpt-oss-120b")
    assert [ask("p", "") for _ in range(11)] == ["ok"] * 11
    assert sent[10][0] - sent[0][0] > 60
    assert sent[0][1]["include_reasoning"] is False


def test_groq_waits_when_asked_then_carries_on(groq):
    answers, sent = groq
    answers += [Answer(429, wait=20), Answer(200, "ok")]
    assert models.load_model("groq:qwen/qwen3.8-27b")("p", "") == "ok"
    assert sent[1][0] - sent[0][0] >= 20
    assert sent[0][1]["reasoning_format"] == "hidden"


@pytest.mark.parametrize("answer", [Answer(429, wait=3000), Answer(401)])
def test_groq_stops_when_waiting_wont_help(groq, answer):
    groq[0].append(answer)
    with pytest.raises(models.CantContinue):
        models.load_model("groq:openai/gpt-oss-120b")("p", "")


def test_groq_refuses_a_cut_off_reply(groq):
    groq[0].append(Answer(200, "half a rew", finish="length"))
    with pytest.raises(RuntimeError, match="incomplete"):
        models.load_model("groq:openai/gpt-oss-120b")("p", "")
