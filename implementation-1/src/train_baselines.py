"""Baseline reproduction + the lineage-generalisation gap.

Trains the literature-standard baselines on gene-content features and
scores the SAME trained pipeline under two splits:

    random            - stratified k-fold, lineage ignored
    lineage-held-out  - leave-one-lineage-out

Only the split changes. Any difference between the two columns is
attributable to lineage structure and nothing else.

    python src/train_baselines.py gentamicin
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, os.path.dirname(__file__))
from evaluate import fold_metrics, summarize          # noqa: E402
from lineage import qualifying_lineages                # noqa: E402
from splits import leave_one_lineage_out, random_split # noqa: E402

PROC = os.path.join(os.path.dirname(__file__), "..", "data", "processed")
RESULTS = os.path.join(os.path.dirname(__file__), "..", "results")

MODELS = {
    # L2 logistic regression: the standard linear baseline for gene
    # presence/absence. class_weight balances the R/S skew.
    "logistic_l2": lambda: LogisticRegression(
        C=1.0, max_iter=3000, class_weight="balanced"
    ),
    # Gradient boosting: the standard non-linear baseline, and the family
    # used by the prior work this reproduces.
    "grad_boost": lambda: HistGradientBoostingClassifier(
        max_iter=250, learning_rate=0.1, max_depth=None, random_state=0
    ),
}


def _fit_predict(name, Xtr, ytr, Xte):
    model = MODELS[name]()
    # HistGradientBoosting needs dense input; the matrix is small enough.
    if name == "grad_boost":
        Xtr, Xte = Xtr.toarray(), Xte.toarray()
    model.fit(Xtr, ytr)
    pred = model.predict(Xte)
    score = (
        model.predict_proba(Xte)[:, 1]
        if hasattr(model, "predict_proba") else None
    )
    return pred, score


def run(antibiotic="gentamicin", min_per_class=25):
    X = sparse.load_npz(os.path.join(PROC, f"features_{antibiotic}.npz")).tocsr()
    meta = pd.read_csv(os.path.join(PROC, f"samples_{antibiotic}.csv"))
    y = meta["y"].values
    groups = meta["lineage"].values

    eligible = qualifying_lineages(y, groups, min_per_class)
    print(f"[{antibiotic}] {X.shape[0]} genomes, {X.shape[1]} genes, "
          f"{len(set(groups))} lineages, {len(eligible)} scoreable folds "
          f"(>={min_per_class}/class)")

    all_folds, summary = [], []
    for model_name in MODELS:
        for split_name, splitter in (
            ("random", lambda: random_split(y, n_splits=5, seed=0)),
            ("lineage_held_out",
             lambda: leave_one_lineage_out(y, groups, eligible=eligible)),
        ):
            per_fold = []
            for fold_id, tr, te in splitter():
                pred, score = _fit_predict(model_name, X[tr], y[tr], X[te])
                m = fold_metrics(y[te], pred, score)
                m.update(model=model_name, split=split_name, fold=fold_id)
                per_fold.append(m)
            all_folds += per_fold
            row = summarize(per_fold)
            row.update(model=model_name, split=split_name)
            summary.append(row)
            print(f"  {model_name:12s} {split_name:17s} "
                  f"mean_f1={row['mean_macro_f1']:.3f} "
                  f"worst_f1={row['worst_macro_f1']:.3f} "
                  f"mean_mcc={row['mean_mcc']:.3f}")

    os.makedirs(RESULTS, exist_ok=True)
    pd.DataFrame(all_folds).to_csv(
        os.path.join(RESULTS, f"per_fold_{antibiotic}.csv"), index=False)
    cols = ["model", "split", "n_folds", "mean_macro_f1", "worst_macro_f1",
            "mean_mcc", "worst_mcc", "mean_auroc", "worst_auroc"]
    gap = pd.DataFrame(summary)[cols]
    gap.to_csv(os.path.join(RESULTS, f"gap_table_{antibiotic}.csv"), index=False)
    print(gap.to_string(index=False))
    return gap


if __name__ == "__main__":
    for ab in sys.argv[1:] or ["gentamicin"]:
        run(ab)
