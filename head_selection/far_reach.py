"""Our first method: Far-Reach. Weights only, no data, no forward pass.

RoPE rotates each pair of key dimensions at its own speed. A pair whose wavelength is shorter than the
text repeats itself, so it cannot tell a far word's distance apart. A pair whose wavelength is longer
than the text never repeats. We score a KV group by the share of its key strength in those slow pairs:

    score = sum over slow pairs of ||W_K||^2  /  sum over all pairs of (||W_K||^2 + ||b_K||^2)

W_K is scaled by the layer's input norm. b_K is the key bias, which some models (Qwen2.5) have; it is
the same for every word, so it adds to the denominator only.
"""
import math

import torch

from .common import model_shape, num_full, top_mask


@torch.no_grad()
def far_reach_scores(model, context_len=4096):
    s = model_shape(model)
    pairs = s.head_dim // 2
    wavelength = 2 * math.pi / model.model.rotary_emb.inv_freq.cpu().double()   # includes Llama-3 scaling
    slow = wavelength > context_len
    out = torch.zeros(s.layers, s.groups, dtype=torch.float64)
    for l, layer in enumerate(model.model.layers):
        attn = layer.self_attn
        w = attn.k_proj.weight.cpu().double() * layer.input_layernorm.weight.cpu().double()
        e = w.view(s.groups, s.head_dim, -1).pow(2).sum(-1)
        energy = e[:, :pairs] + e[:, pairs:]           # RoPE pairs dimension i with i + head_dim / 2
        total = energy.sum(-1)
        if attn.k_proj.bias is not None:
            total = total + attn.k_proj.bias.cpu().double().view(s.groups, s.head_dim).pow(2).sum(-1)
        out[l] = energy[:, slow].sum(-1) / total
    return out


def select_far_reach(model, full_fraction, context_len=4096):
    """Highest scores anywhere in the model stay full, but each layer in the last third keeps at least one."""
    scores = far_reach_scores(model, context_len)
    k, layers = num_full(model, full_fraction), scores.shape[0]
    first_late = layers - layers // 3
    if k < layers - first_late:
        raise ValueError("budget too small to keep one full group in each late layer")
    ranked = scores.clone()
    for l in range(first_late, layers):
        ranked[l, ranked[l].argmax()] += 1e6
    return top_mask(ranked, k)
