"""Zhang et al. 2024 non-EEG detector: RBF SVM, leave-one-patient-out,
EMG and ACC separately, then late fusion.

Usage: python train.py cache_dir [time_budget_seconds] [worker] [n_workers]
Re-run until it says ALL DONE. Every patient/modality is saved as it goes.
"""
import json, os, pickle, sys, time
import numpy as np
from sklearn.svm import SVC

WIN, STEP = 2.0, 1.0
NEG_PER_POS = 5
GRID = [(C, g) for C in (1.0, 10.0) for g in (0.3, 1.0, 3.0)]   # gamma = g / n_features
MODS = ("acc", "emg")

def labels(run, n):
    """tcs: window at least half inside a tonic-clonic seizure. other: touches any seizure."""
    start = np.arange(n) * STEP
    tcs, other = np.zeros(n, bool), np.zeros(n, bool)
    for onset, dur, kind in run["events"]:
        overlap = np.minimum(start + WIN, onset + dur) - np.maximum(start, onset)
        other |= overlap > 0
        if kind == "sz_foc_f2b":
            tcs |= overlap >= WIN / 2
    return tcs, other & ~tcs

def load_runs(cache):
    runs = json.load(open(os.path.join(cache, "runs.json")))
    for r in runs:
        r["path"] = os.path.join(cache, r["name"] + ".npz")
    return runs

def training_pool(cache, runs, seed=0):
    """Per patient: every seizure window and a random pool of non-seizure windows."""
    path = os.path.join(cache, "pool.pkl")
    if os.path.exists(path):
        return pickle.load(open(path, "rb"))
    rng = np.random.default_rng(seed)
    pool = {}
    subs = sorted({r["sub"] for r in runs})
    for sub in subs:
        mine = [r for r in runs if r["sub"] == sub]
        sizes, data = [], []
        for r in mine:
            d = np.load(r["path"])
            x = {m: d[m] for m in MODS}
            if len(x["acc"]):
                data.append((r, x))
        if not data:
            continue
        total = sum(len(x["acc"]) for _, x in data)
        pos = {m: [] for m in MODS}
        neg = {m: [] for m in MODS}
        for r, x in data:
            n = len(x["acc"])
            tcs, other = labels(r, n)
            free = np.flatnonzero(~tcs & ~other)
            take = rng.choice(free, min(len(free), round(8000 * n / total)), replace=False)
            for m in MODS:
                pos[m].append(x[m][tcs])
                neg[m].append(x[m][take])
        pool[sub] = {k: {m: np.vstack(v[m]) for m in MODS} for k, v in (("pos", pos), ("neg", neg))}
        pool[sub]["hours"] = total * STEP / 3600
    pickle.dump(pool, open(path, "wb"))
    return pool

def training_set(pool, subs, mod, rng, every=1):
    P = np.vstack([pool[s]["pos"][mod][::every] for s in subs])
    N = np.vstack([pool[s]["neg"][mod] for s in subs])
    N = N[rng.choice(len(N), min(len(N), NEG_PER_POS * len(P)), replace=False)]
    return np.vstack([P, N]), np.r_[np.ones(len(P)), np.zeros(len(N))]

def scaler(X):
    return X.mean(0), X.std(0) + 1e-9

def tune(pool, train_subs, mod, rng):
    """Inner 3-fold grid search grouped by patient, on every 6th seizure window."""
    folds = [train_subs[i::3] for i in range(3)]
    scores = np.zeros(len(GRID))
    for held in folds:
        X, y = training_set(pool, [s for s in train_subs if s not in held], mod, rng, every=6)
        mu, sd = scaler(X)
        Xt, yt = training_set(pool, held, mod, rng, every=6)
        X, Xt = (X - mu) / sd, (Xt - mu) / sd
        for i, (C, g) in enumerate(GRID):
            pred = SVC(C=C, gamma=g / X.shape[1], cache_size=300).fit(X, y).predict(Xt)
            scores[i] += (pred[yt == 1].mean() + 1 - pred[yt == 0].mean()) / 2   # balanced accuracy
    return GRID[int(scores.argmax())]

def predict(model, X, batch=4096):
    """Same as SVC.predict for an RBF kernel, but with matrix maths (much faster)."""
    sv = model.support_vectors_.astype(np.float32)
    coef = model.dual_coef_[0].astype(np.float32)
    g, b = np.float32(model._gamma), np.float32(model.intercept_[0])
    s2 = (sv ** 2).sum(1)
    out = np.zeros(len(X), bool)
    for a in range(0, len(X), batch):
        x = X[a:a + batch]
        K = x @ sv.T
        K *= 2 * g
        K -= g * (x ** 2).sum(1)[:, None]
        K -= g * s2
        np.exp(K, out=K)
        out[a:a + batch] = K @ coef + b > 0
    return out

def fold(cache, runs, pool, sub, mod, deadline):
    """One leave-one-patient-out fold. Returns True when finished."""
    stem = os.path.join(cache, f"fold_{mod}_{sub}")
    others = [s for s in pool if s != sub]
    seed = [abs(int(sub[4:])), MODS.index(mod)]
    if not os.path.exists(stem + ".model"):
        t = time.time()
        if not os.path.exists(stem + ".grid"):
            json.dump(tune(pool, others, mod, np.random.default_rng(seed)), open(stem + ".grid", "w"))
            print(f"{mod} {sub}: grid search {time.time() - t:.0f}s", flush=True)
        C, g = json.load(open(stem + ".grid"))
        t = time.time()
        X, y = training_set(pool, others, mod, np.random.default_rng(seed + [1]))
        mu, sd = scaler(X)
        model = SVC(C=C, gamma=g / X.shape[1], cache_size=300).fit((X - mu) / sd, y)
        pickle.dump((model, mu, sd, C, g), open(stem + ".tmp", "wb"))
        os.replace(stem + ".tmp", stem + ".model")
        print(f"{mod} {sub}: model C={C} g={g} SVs={len(model.support_)} {time.time() - t:.0f}s", flush=True)
    model, mu, sd, _, _ = pickle.load(open(stem + ".model", "rb"))
    for r in (r for r in runs if r["sub"] == sub):
        out = os.path.join(cache, f"pred_{mod}_{r['name']}.npy")
        if os.path.exists(out):
            continue
        if time.time() > deadline:
            return False
        X = np.load(r["path"])[mod]
        p = predict(model, ((X - mu) / sd).astype(np.float32)) if len(X) else np.zeros(0, bool)
        np.save(out + ".tmp.npy", p)
        os.replace(out + ".tmp.npy", out)
    open(stem + ".done", "w").close()
    return True

def main(cache, budget=1e12, worker=0, workers=1):
    start = time.time()
    runs = load_runs(cache)
    pool = training_pool(cache, runs)
    jobs = [(s, m) for s in sorted(pool) for m in MODS]
    left = lambda: [j for j in jobs if not os.path.exists(os.path.join(cache, f"fold_{j[1]}_{j[0]}.done"))]
    slowest = 0
    for sub, mod in left()[worker::workers]:
        if time.time() - start + slowest > budget:
            break
        t = time.time()
        if not fold(cache, runs, pool, sub, mod, start + budget):
            break
        slowest = max(slowest, time.time() - t)
    if not left():
        print("ALL DONE")
    elif worker == 0:
        print(f"{len(jobs) - len(left())}/{len(jobs)} folds")

if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], float(a[1]) if len(a) > 1 else 1e12, *(int(v) for v in a[2:4]))
