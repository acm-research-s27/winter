"""Baseline 2: BOSCH, arXiv 2604.05942 (ACL 2026). Our re-implementation of Algorithms 1-3.

BOSCH treats the model as a black box: try a set of full/windowed heads, measure accuracy on a small
calibration set, keep what works. It needs data and many forward passes, unlike AoH and Far-Reach.

Differences from the paper, so results are not mistaken for the authors' own:
  * The paper's optimizer is NOMAD (MADS). We use random swaps that keep an improvement. As in the
    paper, every candidate is tried when there are few enough.
  * Swaps keep the number of full groups exact, so the paper's budget penalty is not needed.
  * Stage 2 measures the score DROP, so easy layers get more windowed heads, as the paper's text says.
"""
import itertools
import math
import random

import torch

from .common import model_shape, num_full


def _search(score, mask, cells, n_window, budget, rng):
    """Window exactly n_window of `cells`, everything else fixed. Returns (best mask, best score)."""
    def apply(windowed):
        m = mask.clone()
        for l, g in cells:
            m[l, g] = (l, g) not in windowed
        return m

    if math.comb(len(cells), n_window) <= budget:
        candidates = [set(c) for c in itertools.combinations(cells, n_window)]
        values = [score(apply(c)) for c in candidates]
        best = max(range(len(values)), key=values.__getitem__)
        return apply(candidates[best]), values[best]

    current = set(rng.sample(cells, n_window))
    value = score(apply(current))
    for _ in range(budget - 1):
        n_swap = min(1 + (rng.random() < 0.25), n_window, len(cells) - n_window)
        out = rng.sample(sorted(current), n_swap)
        into = rng.sample([c for c in cells if c not in current], n_swap)
        trial = (current - set(out)) | set(into)
        v = score(apply(trial))
        if v >= value:
            current, value = trial, v
    return apply(current), value


def layer_importance(score, layers, groups, rho, budget, rng):
    """Stage 1: window a share rho of each layer, top layer first, and record the score after each."""
    mask, best = torch.ones(layers, groups, dtype=torch.bool), [0.0] * layers
    for l in reversed(range(layers)):
        mask, best[l] = _search(score, mask, [(l, g) for g in range(groups)], math.ceil(rho * groups), budget, rng)
    return best


def adaptive_counts(best, original, groups, n_window, buckets=(0.0, 0.25, 0.5, 0.75, 1.0)):
    """Stage 2: windowed groups per layer. Layers whose windowing hurts least get the most."""
    layers = len(best)
    drop = [(original - s) / max(original, 1e-9) for s in best] + [0.0]
    own = torch.tensor([drop[l] - drop[l + 1] for l in range(layers)], dtype=torch.float64)
    lo, hi = torch.quantile(own, 0.025), torch.quantile(own, 0.975)
    weight = (own.clamp(lo, hi) - lo) / (hi - lo).clamp(min=1e-12)          # 0 = easy, 1 = hard
    hard_first = sorted(range(layers), key=lambda l: -float(weight[l]))
    rank = {l: i * len(buckets) // layers for i, l in enumerate(hard_first)}
    size = [math.ceil(b * groups) for b in buckets]
    gap, moved = n_window - sum(size[rank[l]] for l in rank), True
    while gap and moved:                                                    # move layers between buckets
        moved, step = False, 1 if gap > 0 else -1
        for l in (hard_first[::-1] if step > 0 else hard_first):
            r = rank[l] + step
            if 0 <= r < len(buckets) and 0 < step * (size[r] - size[rank[l]]) <= step * gap:
                gap -= size[r] - size[rank[l]]
                rank[l], moved = r, True
    counts = [size[rank[l]] for l in range(layers)]
    while gap:                                                              # budget that no bucket step fits
        step = 1 if gap > 0 else -1
        for l in (hard_first[::-1] if step > 0 else hard_first):
            if gap and 0 <= counts[l] + step <= groups:
                counts[l] += step
                gap -= step
    return counts


def grouped_search(score, counts, groups, budget, max_layers, rng):
    """Stage 3: search layers with the same ratio together, most windowed first."""
    mask = torch.ones(len(counts), groups, dtype=torch.bool)
    for n in sorted(set(counts), reverse=True):
        same = [l for l, c in enumerate(counts) if c == n]
        if n == 0:
            continue
        for i in range(0, len(same), max_layers):
            part = same[i:i + max_layers]
            cells = [(l, g) for l in part for g in range(groups)]
            mask, _ = _search(score, mask, cells, n * len(part), budget * len(part), rng)
    return mask


def select_bosch(model, full_fraction, score, budget=100, max_layers=4, seed=0):
    """score(mask) -> accuracy on the calibration set. budget = tries per layer (100 in the paper)."""
    s, rng = model_shape(model), random.Random(seed)
    n_window = s.layers * s.groups - num_full(model, full_fraction)
    original = score(torch.ones(s.layers, s.groups, dtype=torch.bool))
    best = layer_importance(score, s.layers, s.groups, n_window / (s.layers * s.groups), budget, rng)
    counts = adaptive_counts(best, original, s.groups, n_window)
    return grouped_search(score, counts, s.groups, budget, max_layers, rng)
