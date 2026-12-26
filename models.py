"""One function per place a model can run. A model is written as "place:name".

fake:copy                      returns the passage unchanged, for testing the pipeline
colab:google/gemini-...        Colab's built-in AI, no API key (only works inside Colab)
groq:organisation/model-name   an open model on Groq's free plan, needs a GROQ_API_KEY
hf:organisation/model-name     an open model from Hugging Face, run on Colab's GPU
"""

import os
import time

import requests


class CantContinue(Exception):
    """Trying the next item won't help, for example because the free allowance is used up."""



def load_model(spec):
    """Return a function that takes (prompt, passage) and returns the model's text."""
    place, _, name = spec.partition(":")
    if place == "fake" and name == "copy":
        return lambda prompt, passage: passage
    if place == "colab" and name:
        return _colab(name)
    if place == "groq" and name:
        return _groq(name)
    if place == "hf" and name:
        return _hugging_face(name)
    raise ValueError(f"Can't read model '{spec}'. Use colab:<name>, groq:<name>, hf:<name> or fake:copy.")


def _colab(name):
    from google.colab import ai

    available = ai.list_models()
    if name not in available:
        raise ValueError(f"Colab doesn't offer '{name}'. It offers: {', '.join(available)}")
    # Colab gives no control over randomness here, so a second run can differ.
    return lambda prompt, passage: ai.generate_text(prompt, model_name=name)


def _groq(name):
    # Groq's free plan allows 10 requests a minute and 100 a day for each model.
    seconds_between_requests = 6.5
    longest_wait = 120
    headers = {"Authorization": f"Bearer {_secret('GROQ_API_KEY')}"}
    # Reasoning models think before answering. These keep that thinking out of the reply.
    hide_thinking = {"include_reasoning": False} if "gpt-oss" in name else (
        {"reasoning_format": "hidden"} if "qwen" in name else {})
    last_request = float("-inf")

    def ask(prompt, passage):
        nonlocal last_request
        for _ in range(5):
            time.sleep(max(0, last_request + seconds_between_requests - time.monotonic()))
            last_request = time.monotonic()
            response = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers=headers,
                json={"model": name, "messages": [{"role": "user", "content": prompt}],
                      "max_completion_tokens": 4096, **hide_thinking},
                timeout=120,
            )
            if response.status_code != 429:
                break
            wait = float(response.headers.get("retry-after", 30))
            if wait > longest_wait:
                raise CantContinue(f"Groq's daily limit is used up. Try again in about {wait / 60:.0f} minutes.")
            print(f"  Groq asked us to wait {wait:.0f} seconds")
            time.sleep(wait)
        if response.status_code == 401:
            raise CantContinue("Groq rejected the key. Check the GROQ_API_KEY secret.")
        if response.status_code != 200:
            raise RuntimeError(f"Groq answered with error {response.status_code}: {response.text[:300]}")
        choice = response.json()["choices"][0]
        if choice["finish_reason"] != "stop":
            raise RuntimeError(f"the reply is incomplete ({choice['finish_reason']})")
        return choice["message"]["content"]

    return ask


def _secret(name):
    if name in os.environ:
        return os.environ[name]
    from google.colab import userdata

    return userdata.get(name).strip()


def _hugging_face(name):
    from transformers import pipeline

    generator = pipeline("text-generation", model=name, device_map="auto", dtype="auto")
    limit = 2048

    def ask(prompt, passage):
        # do_sample=False makes the model give the same answer every time.
        reply = generator(
            [{"role": "user", "content": prompt}],
            max_new_tokens=limit,
            do_sample=False,
            return_full_text=False,
        )[0]["generated_text"]
        if len(generator.tokenizer(reply)["input_ids"]) >= limit:
            raise RuntimeError(f"the reply hit the {limit}-token limit and may be cut off")
        return reply

    return ask
