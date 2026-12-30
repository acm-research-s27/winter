"""Turn window predictions into alarms and score them like Zhang et al. 2024.

Usage: python evaluate.py cache_dir     (after train.py says ALL DONE)
"""
import json, os, sys
import numpy as np
from train import STEP, WIN, load_runs

BLOCK = 20                      # consecutive windows (21 s of data)
NEEDED = {"ACC": 18, "EMG": 18, "ACC & EMG": 36}   # 36/40 is the paper's; 18/20 is our assumption
PAPER = {"ACC": (95.5, 13.9), "EMG": (97.7, 30.9), "ACC & EMG": (88.6, 0.8)}

def block_starts(votes, needed):
    """Start times (s) of every 20-window block with enough positive votes."""
    if len(votes) < BLOCK:
        return np.zeros(0)
    total = np.convolve(votes, np.ones(BLOCK, int), mode="valid")
    return np.flatnonzero(total >= needed) * STEP

def merge(starts, gap):
    """Join blocks into one alarm if the next starts within `gap` s of the last one ending."""
    length = (BLOCK - 1) * STEP + WIN
    if not len(starts):
        return []
    cut = np.flatnonzero(np.diff(starts) > length + gap) + 1
    return [(g[0], g[-1] + length, g) for g in np.split(starts, cut)]

def score(runs, cache, name, gap=0.0, needed=None):
    mods = ["acc", "emg"] if name == "ACC & EMG" else [name.lower()]
    found = total = false = windows = 0
    patients = set()
    for r in runs:
        preds = [np.load(os.path.join(cache, f"pred_{m}_{r['name']}.npy")) for m in mods]
        if not len(preds[0]):
            continue                            # recording without a needed modality
        n = len(preds[0])
        windows += n
        patients.add(r["sub"])
        votes = sum(p.astype(int) for p in preds)
        alarms = merge(block_starts(votes, needed or NEEDED[name]), gap)
        tcs = [(o, o + d) for o, d, k in r["events"] if k == "sz_foc_f2b" and o < n * STEP]
        for on, off in tcs:                     # detected: a block starts inside the seizure
            total += 1
            found += any(((g >= on) & (g <= off)).any() for _, _, g in alarms)
        false += sum(not any(a < off and b > on for on, off in tcs) for a, b, _ in alarms)
    hours = windows * STEP / 3600
    return {"found": found, "total": total, "sensitivity": 100 * found / total,
            "false_alarms": false, "fp_per_24h": false / hours * 24,
            "hours": round(hours, 1), "patients": len(patients)}

def main(cache):
    runs = load_runs(cache)
    out = {}
    print("detector     ours: sens  FP/24h | paper: sens  FP/24h")
    for name in PAPER:
        r = out[name] = score(runs, cache, name)
        r["paper_sensitivity"], r["paper_fp_per_24h"] = PAPER[name]
        r["if_alarms_under_60s_apart_are_merged"] = score(runs, cache, name, gap=60)
        print(f"{name:10s} {r['found']}/{r['total']} {r['sensitivity']:5.1f}% {r['fp_per_24h']:6.2f} | "
              f"{PAPER[name][0]}% {PAPER[name][1]}   "
              f"(60 s merge: {r['if_alarms_under_60s_apart_are_merged']['fp_per_24h']:.2f})")
    out["single_signal_threshold_sweep"] = {
        name: {k: score(runs, cache, name, needed=k) for k in (10, 12, 14, 16, 18, 20)} for name in ("ACC", "EMG")}
    for name, sweep in out["single_signal_threshold_sweep"].items():
        for k, r in sweep.items():
            print(f"  {name} >= {k}/20: {r['found']}/{r['total']}  {r['fp_per_24h']:.2f} FP/24h")
    out["fused_threshold_sweep"] = {k: score(runs, cache, "ACC & EMG", needed=k) for k in (24, 28, 32, 34, 36, 38, 40)}
    for k, r in out["fused_threshold_sweep"].items():
        print(f"  fused >= {k}/40: {r['found']}/{r['total']}  {r['fp_per_24h']:.2f} FP/24h")
    print(out["ACC & EMG"]["patients"], "patients,", out["ACC & EMG"]["hours"], "hours")
    os.makedirs("results", exist_ok=True)
    json.dump(out, open("results/metrics.json", "w"), indent=2)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "cache")
