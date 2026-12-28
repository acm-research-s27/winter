# CLOCK IT 💅: **C**utting 🔪 **L**LM 🤖 **O**verhead 🙆 by **C**hoosing 👏 **K**ey 🔑 Heads 💀

## 📌 Project Summary
Language models get slow and memory-hungry on long texts because every attention head looks back at every earlier word. Many heads don't need to. If a head only sees a recent window of words (sliding-window attention), the model can forget that head's older words and save memory.

The hard part is choosing which heads keep the full view. This first implementation compares three ways to choose, all without any training:

| Method | What it looks at | Needs data? | Runs the model? |
|---|---|---|---|
| [AoH](head_selection/aoh.py) (published baseline) | How focused each head's query-key weights are | No | No |
| [BOSCH](head_selection/bosch.py) (published baseline) | Accuracy after trying many head choices | Yes, 64 made-up examples | Thousands of times |
| [Far-Reach](head_selection/far_reach.py) (ours, first version) | How much of a head's key weights can tell far words apart | No | No |

## 🎯 Motivation
Windowing every head hurts answers, because some heads fetch facts from far back in the text. Searching for the right heads works, but it is slow and needs example data. We want a choice that is nearly free: read the model's weights once, pick the heads, done.

## 🧩 Novelty
- **A score based on position, not only content**: Models with rotary position embeddings (RoPE) turn each pair of key dimensions at its own speed. Fast pairs repeat within a long text, so they can't tell how far away a word is. Slow pairs never repeat. Far-Reach scores a head by the share of its key strength in the slow pairs.
- **One formula for different models**: It reads the RoPE speeds and the key bias (if there is one) from the model itself, so nothing is tuned per model.
- **Free split across layers**: AoH keeps the same number of full heads in every layer. We let layers compete, and only require that each layer in the last third keeps at least one full group.

## 🧠 Methodology
1. **Dataset**: Uses the [LongBench](https://huggingface.co/datasets/THUDM/LongBench) dataset: 6 question-answering tasks, 300 questions per model
   - 150 development questions (25 per task), used while building the method
   - 150 new questions from the 3 multi-document tasks, not used to build it
2. **Architecture**: Llama-3.2-1B-Instruct, Qwen1.5-1.8B, Qwen3-1.7B, SmolLM2-1.7B-Instruct and granite-3.1-2b-instruct, plus Qwen2.5-1.5B-Instruct on the new questions
   - 25% of heads keep full attention; the rest see the last 512 tokens plus the first 16
   - Heads that share a key/value pair switch together, since memory is only saved when the whole group is windowed
   - Weights are never changed
3. **Evaluation**:
   - Texts are cut to 4,096 tokens, with LongBench's official prompts
   - Every method keeps the same number of full heads
   - Differences are averaged over models, with 95% ranges from resampling the questions
4. **Metrics**:
   - F1: word overlap between the model's answer and the correct answer (0 to 100, higher is better)

#### Additional Methodology:

**Results on the development questions (F1)**

| Model | Full attention | **Far-Reach** | AoH | Random heads |
|---|---|---|---|---|
| Llama-3.2-1B | 35.6 | **29.1** | 25.7 | 26.9 |
| Qwen1.5-1.8B | 27.6 | **25.3** | 23.3 | 23.3 |
| Qwen3-1.7B | 35.5 | **38.1** | 31.2 | 22.9 |
| SmolLM2-1.7B | 37.1 | **35.3** | 30.9 | 25.4 |
| granite-3.1-2b | 38.5 | **36.4** | 31.1 | 27.4 |
| **Average** | 34.9 | **32.8** | 28.4 | 25.2 |

- **Development questions**: Far-Reach beats AoH on all 5 models, by 4.4 points on average (95% range 2.7 to 6.2).
- **New questions**: Far-Reach and AoH tie across 6 models (difference 0.0, range -1.4 to 1.4). The lead did not carry over, so this is a starting point and not a final method.
- **Where the gain comes from**: giving AoH the same free split across layers closes much of the gap. Far-Reach is then ahead by 1.4 points (range -0.2 to 2.9), which is not a clear win.
- **Against LPS**, another published score that needs example text: a tie (+0.4, range -1.7 to 2.4, 3 models).
- **BOSCH** is included as code only. We have not measured it on these questions, so we make no claim against it.

These numbers come from our research code. The code here is a cleaned-up version. On Llama-3.2-1B and Qwen3-1.7B it gives the same AoH and Far-Reach scores and picks the same Far-Reach heads, but the full table has not been rerun with it.

**How our versions differ from the papers**
- **AoH**: follows the paper's Algorithm 1. If the budget doesn't divide evenly across layers, leftover groups go to the best remaining scores.
- **BOSCH**: follows the paper's three stages, but uses a simple swap search in place of the NOMAD optimizer.

**Run it**
```bash
pip install -r requirements.txt
python test_methods.py    # quick checks on a tiny random model, no downloads
```
Download LongBench's `data.zip`, unzip it, and point `--data` at the folder with the `.jsonl` files:
```bash
python run.py --model unsloth/Llama-3.2-1B-Instruct --data data/longbench --methods full window aoh far_reach
```
Add `bosch` to `--methods` to run the search. It is slow at the paper's settings; use `--bosch-budget 5 --bosch-examples 8` for a quick try.

## 🌍 Impact
A good head choice could let existing models handle long texts on laptops and phones with much less memory, without retraining and without collecting data. At 25% full heads, a 4,096-token text would need roughly a third of the usual attention memory (computed, not measured: this code hides old words to test answer quality and does not delete them yet).

#### Future Work
- **Hold the lead on new questions**: find a score that beats AoH beyond the development set.
- **Compare with BOSCH directly**: run the full search on the same models and questions.
- **Real memory savings**: delete the windowed heads' old words instead of hiding them.

**Additional Sources:**
- [Autonomy-of-Heads: Data-Free Sparse Attention from Frozen Query-Key Geometry](https://arxiv.org/abs/2608.06849) (AoH)
- [BOSCH: Black-Box Binary Optimization for Short-Context Attention-Head Selection in LLMs](https://arxiv.org/abs/2604.05942) (ACL 2026)
- Revealing Long-context Potential of Attention Heads via Frequency Kernels (LPS, ICML 2026)
- [LongBench](https://github.com/THUDM/LongBench) (prompts in `longbench_prompts.json`, MIT license)
