"""Runs a normal Hugging Face model with some KV groups windowed, without changing its weights.

A windowed head sees the last `window` words plus the first `sinks` words (StreamingLLM). This hides old
words to measure answer quality. It does not delete them, so it does not save memory or time by itself.
Batch size 1, no padding.
"""
import torch
import torch.nn.functional as F
from transformers import AttentionInterface

NAME = "head_window"
_state = {"mask": None, "window": 512, "sinks": 16}


def set_mask(mask, window=512, sinks=16):
    """mask: bool [layers, groups], True = full attention. None = full attention everywhere."""
    _state.update(mask=mask, window=window, sinks=sinks)


def _attention(module, query, key, value, attention_mask, scaling=None, dropout=0.0, **kwargs):
    groups, q_len, k_len = key.shape[1], query.shape[2], key.shape[2]
    per_group = query.shape[1] // groups
    key, value = (x.repeat_interleave(per_group, dim=1) for x in (key, value))
    pos_k = torch.arange(k_len, device=query.device)
    pos_q = pos_k[-q_len:, None]                       # works while reading and while writing with a cache
    causal = pos_k <= pos_q
    near = causal & ((pos_k > pos_q - _state["window"]) | (pos_k < _state["sinks"]))

    full = torch.ones(groups, dtype=torch.bool) if _state["mask"] is None else _state["mask"][module.layer_idx]
    full = full.repeat_interleave(per_group).to(query.device)
    out = torch.empty_like(query)
    for heads, allowed in ((full, causal), (~full, near)):
        if heads.any():
            out[:, heads] = F.scaled_dot_product_attention(
                query[:, heads], key[:, heads], value[:, heads], attn_mask=allowed, scale=scaling)
    return out.transpose(1, 2).contiguous(), None


AttentionInterface.register(NAME, _attention)
