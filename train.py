"""Cross-patient evaluation of which non-EEG signals catch FBTC seizures.

Usage: python train.py [cache_dir]
"""
import json, os, sys
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupKFold
from features import WIN, STEP

# Step 1: which sensors can go?  Step 2: how much motion detail can go?
CONFIGS = {"Motion + heart rate + EMG": ["motion", "hr", "emg"],
           "Motion + heart rate": ["motion", "hr"],
           "Motion only": ["motion"],
           "Heart rate only": ["hr"],
           "EMG only": ["emg"],
           "Accelerometer 25 Hz + heart rate": ["acc25", "hr"],
           "Accelerometer 10 Hz + heart rate": ["acc10", "hr"],
           "Accelerometer 5 Hz + heart rate": ["acc5", "hr"]}
MAX_ALARM = 300  # seconds
BUDGETS = [1, 5, 10, 24]  # false alarms per 24 h

def load(cache):
    runs = json.load(open(os.path.join(cache, "runs.json")))
    runs = [r for r in runs if os.path.exists(os.path.join(cache, r["name"] + ".npz"))]
    for r in runs:
        d = np.load(os.path.join(cache, r["name"] + ".npz"))
        r["X"] = {k: d[k] for k in ("hr", "emg", "motion", "acc10", "acc5")}
        r["X"]["acc25"] = d["motion"][:, :5]  # accelerometer columns only
        n = len(d["hr"])
        start = np.arange(n) * STEP
        r["y"] = np.zeros(n, bool)        # FBTC windows
        r["ignore"] = np.zeros(n, bool)   # other seizures, or partial overlap
        for onset, dur, kind in r["events"]:
            overlap = np.minimum(start + WIN, onset + dur) - np.maximum(start, onset)
            if kind == "sz_foc_f2b":
                r["y"] |= overlap >= WIN / 2
            r["ignore"] |= overlap > 0
        r["ignore"] &= ~r["y"]
    return runs

def alarms(p, thr):
    """Merge above-threshold windows less than 60 s apart into one alarm."""
    idx = np.flatnonzero(p >= thr)
    if idx.size == 0:
        return []
    cut = np.flatnonzero(np.diff(idx) * STEP > 60) + 1
    out = []
    for g in np.split(idx, cut):
        a, end = g[0] * STEP, g[-1] * STEP + WIN
        # An alarm that stays on counts again every 5 minutes, so a detector
        # that never switches off cannot look like it has no false alarms.
        while end - a > MAX_ALARM:
            out.append((a, a + MAX_ALARM))
            a += MAX_ALARM
        out.append((a, end))
    return out

def score(runs, probs, thr):
    found = total = false = 0
    hours = 0.0
    delays = []
    for r, p in zip(runs, probs):
        al = alarms(p, thr)
        hours += len(p) * STEP / 3600
        for onset, dur, kind in r["events"]:
            if kind != "sz_foc_f2b":
                continue
            total += 1
            hit = [a for a in al if a[0] < onset + dur + 30 and a[1] > onset]
            if hit:
                found += 1
                delays.append(max(hit[0][0] + WIN - onset, 0))
        for a, b in al:  # alarms that touch no seizure of any type
            if not any(a < o + d + 30 and b > o for o, d, _ in r["events"]):
                false += 1
    return found, total, false / hours * 24, delays, hours

def cross_validate(runs, parts, seed=0):
    X = [np.nan_to_num(np.column_stack([r["X"][k] for k in parts]), posinf=1e6, neginf=-1e6) for r in runs]
    groups = [r["sub"] for r in runs]
    probs = [None] * len(runs)
    rng = np.random.default_rng(seed)
    for train, test in GroupKFold(5).split(runs, groups=groups):
        Xp = np.vstack([X[i][runs[i]["y"]] for i in train])
        Xn = np.vstack([X[i][~runs[i]["y"] & ~runs[i]["ignore"]] for i in train])
        Xn = Xn[rng.choice(len(Xn), min(20000, len(Xn)), replace=False)]
        model = RandomForestClassifier(n_estimators=100, min_samples_leaf=5, max_features="sqrt",
                                       class_weight="balanced_subsample", n_jobs=-1, random_state=seed)
        model.fit(np.vstack([Xp, Xn]), np.r_[np.ones(len(Xp)), np.zeros(len(Xn))])
        for i in test:
            p = model.predict_proba(X[i])[:, 1]
            probs[i] = np.convolve(p, np.ones(3) / 3, mode="same")
    return probs

def evaluate(runs, parts):
    probs = cross_validate(runs, parts)
    allp = np.concatenate(probs)
    thrs = np.unique(np.r_[np.quantile(allp, 1 - np.logspace(-1, -5, 120)), np.linspace(0.05, 1, 60)])
    pts = []
    for t in thrs:
        found, total, fa, delays, hours = score(runs, probs, t)
        pts.append([fa, found / total, found, total, float(np.median(delays)) if delays else None, float(t)])
    return sorted(pts, key=lambda p: p[:2])

def main(cache, only=None):
    os.makedirs("results", exist_ok=True)
    runs = load(cache)
    for name, parts in CONFIGS.items():
        path = os.path.join(cache, "curve - " + name + ".json")
        if (only is None or name in only) and not os.path.exists(path):
            json.dump(evaluate(runs, parts), open(path, "w"))
            print("done", name, flush=True)
    paths = {name: os.path.join(cache, "curve - " + name + ".json") for name in CONFIGS}
    if all(os.path.exists(p) for p in paths.values()):
        report(runs, {name: json.load(open(p)) for name, p in paths.items()})

def report(runs, curves):
    hours = sum(len(r["y"]) for r in runs) * STEP / 3600
    total = sum(e[2] == "sz_foc_f2b" for r in runs for e in r["events"])
    results = {}
    for name, pts in curves.items():
        results[name] = {}
        for b in BUDGETS:
            ok = [p for p in pts if p[0] <= b]
            best = max(ok, key=lambda p: (p[1], -p[0])) if ok else None
            results[name][b] = best and dict(zip(["fa_per_24h", "sensitivity", "found", "total", "median_delay_s", "threshold"], best))
        print(name, {b: v and (v["found"], v["total"], round(v["fa_per_24h"], 2), v["median_delay_s"]) for b, v in results[name].items()})
    meta = {"runs": len(runs), "patients": len({r["sub"] for r in runs}), "hours": round(hours, 1), "seizures": total}
    print(meta)
    json.dump({"data": meta, "results": results}, open("results/metrics.json", "w"), indent=2)
    names = list(CONFIGS)
    for fname, group, title in [("sensors.png", names[:5], "Removing sensors"),
                                ("motion_detail.png", [names[1]] + names[5:], "Cutting motion detail")]:
        plt.figure(figsize=(8, 5))
        for name in group:
            fa = np.array([p[0] for p in curves[name]])
            se = np.maximum.accumulate([p[1] for p in curves[name]])
            plt.step(np.maximum(fa, 0.01), 100 * se, where="post", label=name)
        plt.xscale("log"); plt.xlim(0.3, 100); plt.ylim(0, 100)
        plt.xlabel("False alarms per 24 h (log scale)"); plt.ylabel("Tonic-clonic seizures detected (%)")
        plt.title(f"{title}: {total} seizures, {meta['patients']} patients")
        plt.grid(alpha=0.3); plt.legend(loc="lower right", fontsize=8); plt.tight_layout()
        plt.savefig("results/" + fname, dpi=150); plt.close()

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "cache", sys.argv[2:] or None)
