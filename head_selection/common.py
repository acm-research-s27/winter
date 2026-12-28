"""Shared helpers. A "unit" is one KV group: the heads that share a key/value pair.

Every method returns a bool mask [layers, KV groups]: True = full attention, False = sliding window.
A KV group switches as a whole, because memory is only saved when the whole group is windowed.
"""
from dataclasses import dataclass

import torch


@dataclass
class Shape:
    layers: int
    heads: int
    groups: int
    head_dim: int

    @property
    def heads_per_group(self):
        return self.heads // self.groups


def model_shape(model):
    c = model.config
    return Shape(c.num_hidden_layers, c.num_attention_heads, c.num_key_value_heads,
                 getattr(c, "head_dim", None) or c.hidden_size // c.num_attention_heads)


def num_full(model, full_fraction):
    s = model_shape(model)
    return round(full_fraction * s.layers * s.groups)


def top_mask(scores, k):
    """Full attention for the k highest scores in the whole model."""
    mask = torch.zeros(scores.numel(), dtype=torch.bool)
    mask[scores.flatten().topk(k).indices] = True
    return mask.view_as(scores)
