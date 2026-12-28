"""Baseline 1: Autonomy-of-Heads (AoH), arXiv 2608.06849. Our re-implementation of Algorithm 1.

Weights only, no data. Each head is scored by the effective rank of its query-key matrix W_Q^T W_K.
Low effective rank = a few dominant matching directions = "retrieval" head = keeps full attention.
"""
import torch

from .common import model_shape, num_full


@torch.no_grad()
def effective_rank(wq, wk):
    """wq, wk: [head_dim, hidden]. Uses the small head_dim x head_dim matrix from Eq. 5-6."""
    c = (wq @ wq.T) @ (wk @ wk.T)
    sigma = torch.linalg.eigvals(c).real.clamp(min=0).sqrt()
    p = sigma / sigma.sum()
    p = p[p > 0]
    return torch.exp(-(p * p.log()).sum())


@torch.no_grad()
def aoh_scores(model):
    """[layers, groups], higher = more retrieval-like (negative mean effective rank of the group's heads)."""
    s = model_shape(model)
    out = torch.zeros(s.layers, s.groups, dtype=torch.float64)
    for l, layer in enumerate(model.model.layers):
        q = layer.self_attn.q_proj.weight.cpu().double().view(s.heads, s.head_dim, -1)
        k = layer.self_attn.k_proj.weight.cpu().double().view(s.groups, s.head_dim, -1)
        for h in range(s.heads):
            g = h // s.heads_per_group
            out[l, g] -= effective_rank(q[h], k[g]) / s.heads_per_group
    return out


def select_aoh(model, full_fraction):
    """The same number of full groups in every layer, as in the paper. If the budget does not divide
    evenly, the leftover groups go to the best remaining scores, so all methods use equal memory."""
    scores = aoh_scores(model)
    k, layers = num_full(model, full_fraction), scores.shape[0]
    mask = torch.zeros_like(scores, dtype=torch.bool)
    if k // layers:
        mask.scatter_(1, scores.topk(k // layers, dim=1).indices, True)
    left = k - int(mask.sum())
    if left:
        mask.view(-1)[scores.masked_fill(mask, float("-inf")).flatten().topk(left).indices] = True
    return mask
