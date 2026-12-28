"""Quick checks on a tiny random model (CPU, seconds, no downloads): python test_methods.py"""
import torch
from transformers import LlamaConfig, LlamaForCausalLM

from head_selection.aoh import aoh_scores, select_aoh
from head_selection.bosch import adaptive_counts, select_bosch
from head_selection.common import num_full
from head_selection.far_reach import far_reach_scores, select_far_reach
from head_selection.windowed_attention import NAME, set_mask


def tiny(attn):
    torch.manual_seed(0)
    c = LlamaConfig(vocab_size=100, hidden_size=64, intermediate_size=64, num_hidden_layers=6, num_attention_heads=8,
                    num_key_value_heads=4, max_position_embeddings=512)
    return LlamaForCausalLM._from_config(c, attn_implementation=attn).eval()


@torch.no_grad()
def main():
    model, normal = tiny(NAME), tiny("eager")
    x = torch.randint(0, 100, (1, 80))

    set_mask(None)
    assert torch.allclose(model(x).logits, normal(x).logits, atol=1e-4), "full attention must equal the normal model"

    one = torch.ones(6, 4, dtype=torch.bool)
    one[0, 2] = False
    set_mask(one, window=16, sinks=4)
    whole = model(x).logits
    assert not torch.allclose(whole, normal(x).logits, atol=1e-4), "windowing a group must change the output"
    past = model(x[:, :60], use_cache=True).past_key_values
    steps = torch.cat([model(x[:, i:i + 1], past_key_values=past).logits for i in range(60, 80)], 1)
    assert torch.allclose(steps, whole[:, 60:], atol=1e-4), "word by word must equal one read"

    set_mask(torch.zeros(6, 4, dtype=torch.bool), window=16, sinks=0)
    y = x.clone()
    y[0, 0] = (y[0, 0] + 1) % 100
    a, b = model.model.layers[0], []
    a.register_forward_hook(lambda m, i, o: b.append((o[0] if isinstance(o, tuple) else o).reshape(80, -1)))
    model(x), model(y)
    moved = (b[0] - b[1]).abs().sum(-1) > 1e-6
    assert moved[:16].all() and not moved[16:].any(), "word 0 must be visible to exactly 16 words"

    m = aoh_scores(model)
    q, k = model.model.layers[1].self_attn.q_proj.weight.double(), model.model.layers[1].self_attn.k_proj.weight.double()
    er = []
    for h in (0, 1):                                     # the slow definition: SVD of the full W_Q^T W_K
        s = torch.linalg.svdvals(q[h * 8:h * 8 + 8].T @ k[:8])[:8]
        s = s / s.sum()
        er.append(float(torch.exp(-(s * s.log()).sum())))
    assert abs(float(m[1, 0]) + sum(er) / 2) < 1e-6, "fast effective rank must equal the full SVD"
    assert ((far_reach_scores(model, 256) >= 0) & (far_reach_scores(model, 256) <= 1)).all()

    for f in (0.25, 0.5):
        assert int(select_aoh(model, f).sum()) == int(select_far_reach(model, f).sum()) == num_full(model, f)
    assert select_aoh(model, 0.25).sum(1).tolist() == [1] * 6

    for n in range(25):
        assert sum(adaptive_counts([.9, .2, .5, .8, .1, .7], 1.0, 4, n)) == n

    need = {(1, 2), (4, 0), (4, 3)}                       # BOSCH should find the groups that matter
    score = lambda z: sum(bool(z[c]) for c in need) / len(need)
    found = select_bosch(model, 0.25, score, budget=20)
    assert int(found.sum()) == num_full(model, 0.25) and score(found) == 1.0
    print("all checks passed")


if __name__ == "__main__":
    main()
