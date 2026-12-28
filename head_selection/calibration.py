"""BOSCH's calibration set: made-up "needle in a haystack" texts, used only to choose heads.

A code is hidden in filler text and asked for at the end. The score is the share of texts where the model
predicts every word of the code correctly in one read, with no writing step (Eq. 4 in the paper).
"""
import random

import torch

from .windowed_attention import set_mask

FILLER = ["The morning train was late again.", "She painted the fence green.", "A light rain fell on the harbor.",
          "They planted beans behind the shed.", "The library closes early on Sundays.", "He fixed the old radio.",
          "Two cats slept near the window.", "The bakery sold out of rye bread."]
CITIES = ["Lisbon", "Oslo", "Cairo", "Quito", "Hanoi", "Dublin", "Nairobi", "Lima", "Kyoto", "Riga"]


def make_needles(tokenizer, n=64, length=2048, seed=0):
    rng, items = random.Random(seed), []
    enc = lambda t: tokenizer(t, add_special_tokens=False).input_ids
    bos = [tokenizer.bos_token_id] if tokenizer.bos_token_id is not None else []
    for _ in range(n):
        city, code = rng.choice(CITIES), str(rng.randrange(10000, 100000))
        needle = enc(f" The secret code for {city} is {code}.")
        ask, answer = enc(f"\nThe secret code for {city} is"), enc(f" {code}")
        filler, room = [], length - len(bos) - len(needle) - len(ask) - len(answer)
        while len(filler) < room:
            filler += enc(" " + rng.choice(FILLER))
        at = rng.randrange(0, max(1, room // 2))        # early enough to fall outside the window
        text = bos + filler[:at] + needle + filler[at:room] + ask
        items.append((text + answer, len(answer)))
    return items


def needle_scorer(model, items, window=512, sinks=16):
    @torch.no_grad()
    def score(mask):
        set_mask(mask, window, sinks)
        right = 0
        for ids, n in items:
            x = torch.tensor([ids], device=model.device)
            predicted = model(input_ids=x, use_cache=False, logits_to_keep=n + 1).logits[0, :-1].argmax(-1)
            right += bool((predicted == x[0, -n:]).all())
        return right / len(items)
    return score
