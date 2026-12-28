"""Choose which KV groups keep full attention, then measure answers on real LongBench questions.

    python run.py --model unsloth/Llama-3.2-1B-Instruct --data data/longbench --methods full window aoh far_reach

BOSCH also works (add `bosch`) but needs thousands of forward passes; lower --bosch-budget to try it.
"""
import argparse
import collections
import json
import re
import string
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from head_selection.aoh import select_aoh
from head_selection.bosch import select_bosch
from head_selection.calibration import make_needles, needle_scorer
from head_selection.common import model_shape
from head_selection.far_reach import select_far_reach
from head_selection.windowed_attention import NAME, set_mask

# Official LongBench prompts and answer lengths (github.com/THUDM/LongBench, MIT license)
TASKS = json.loads((Path(__file__).parent / "longbench_prompts.json").read_text())


def normalize(text):
    text = "".join(c for c in text.lower() if c not in string.punctuation)
    return re.sub(r"\b(a|an|the)\b", " ", text).split()


def f1(prediction, answers):
    best = 0.0
    for answer in answers:
        p, a = normalize(prediction), normalize(answer)
        same = sum((collections.Counter(p) & collections.Counter(a)).values())
        if same:
            best = max(best, 2 * same / (len(p) + len(a)))
    return 100 * best


def load_questions(folder, per_task, start=0):
    rows = []
    for task in TASKS:
        with open(Path(folder) / f"{task}.jsonl", encoding="utf-8") as f:
            lines = [json.loads(line) for line in f][start:start + per_task]
        rows += [(task, TASKS[task]["prompt"].format(context=r["context"], input=r["input"]), r["answers"]) for r in lines]
    return rows


def build_prompt(tokenizer, task, prompt, max_tokens):
    """Cuts the middle out of long prompts, as LongBench does, and leaves 96 tokens of room."""
    ids, room = tokenizer(prompt, add_special_tokens=False).input_ids, max_tokens - 96
    if len(ids) > room:
        prompt = tokenizer.decode(ids[:room // 2]) + tokenizer.decode(ids[-(room // 2):])
    if task != "triviaqa" and tokenizer.chat_template:      # LongBench uses no chat format for triviaqa
        prompt = tokenizer.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False,
                                               add_generation_prompt=True, enable_thinking=False)
    return tokenizer(prompt, add_special_tokens=False).input_ids


@torch.no_grad()
def answer(model, tokenizer, ids, max_new_tokens):
    x = torch.tensor([ids], device=model.device)
    out = model.generate(x, attention_mask=torch.ones_like(x), do_sample=False, max_new_tokens=max_new_tokens,
                         pad_token_id=tokenizer.eos_token_id)
    return tokenizer.decode(out[0, len(ids):], skip_special_tokens=True).strip()


def choose(method, model, tokenizer, args):
    shape = model_shape(model)
    if method == "full":
        return torch.ones(shape.layers, shape.groups, dtype=torch.bool)
    if method == "window":
        return torch.zeros(shape.layers, shape.groups, dtype=torch.bool)
    if method == "aoh":
        return select_aoh(model, args.full_fraction)
    if method == "far_reach":
        return select_far_reach(model, args.full_fraction, args.max_tokens)
    items = make_needles(tokenizer, args.bosch_examples)
    return select_bosch(model, args.full_fraction, needle_scorer(model, items, args.window, args.sinks), args.bosch_budget)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="unsloth/Llama-3.2-1B-Instruct")
    p.add_argument("--data", default="data/longbench", help="folder with the LongBench .jsonl files")
    p.add_argument("--methods", nargs="+", default=["full", "window", "aoh", "far_reach"],
                   choices=["full", "window", "aoh", "far_reach", "bosch"])
    p.add_argument("--full-fraction", type=float, default=0.25, help="share of KV groups that keep full attention")
    p.add_argument("--window", type=int, default=512)
    p.add_argument("--sinks", type=int, default=16)
    p.add_argument("--max-tokens", type=int, default=4096)
    p.add_argument("--per-task", type=int, default=25)
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--bosch-budget", type=int, default=100)
    p.add_argument("--bosch-examples", type=int, default=64)
    p.add_argument("--out", default="results")
    args = p.parse_args()

    device = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=torch.float32 if device == "cpu" else torch.float16, attn_implementation=NAME).to(device).eval()
    questions = load_questions(args.data, args.per_task, args.start)

    results = {}
    for method in args.methods:
        mask = choose(method, model, tokenizer, args)
        set_mask(mask, args.window, args.sinks)
        rows = []
        for task, prompt, answers in questions:
            ids = build_prompt(tokenizer, task, prompt, args.max_tokens)
            text = answer(model, tokenizer, ids, TASKS[task]["max_new_tokens"])
            if task == "triviaqa":
                text = text.split("\n")[0]
            rows.append({"task": task, "prediction": text, "answers": answers, "f1": f1(text, answers)})
        mean = sum(r["f1"] for r in rows) / len(rows)
        results[method] = {"f1": mean, "full_groups": int(mask.sum()), "mask": mask.int().tolist(), "rows": rows}
        print(f"{method:10s} full groups {int(mask.sum()):4d} of {mask.numel()}   F1 {mean:.1f}", flush=True)

    Path(args.out).mkdir(exist_ok=True)
    with open(Path(args.out) / f"{args.model.split('/')[-1]}.json", "w") as f:
        json.dump({"args": vars(args), "results": results}, f)


if __name__ == "__main__":
    main()
