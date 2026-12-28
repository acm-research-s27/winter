"""Metrics for CLADE.

Reports mean-across-lineages AND worst-lineage for every metric.

The mean is what the literature reports. The worst is what a clinician
using the tool on an unfamiliar lineage actually experiences, and it is
the headline metric for this project. A model can hold a strong mean
while failing completely on one lineage, and only the worst-case column
makes that visible.
"""
import numpy as np
import pandas as pd
from sklearn.metrics import (
    f1_score, matthews_corrcoef, roc_auc_score, balanced_accuracy_score,
)


def fold_metrics(y_true, y_pred, y_score=None):
    out = {
        "n": len(y_true),
        "n_resistant": int(np.sum(y_true == 1)),
        "n_susceptible": int(np.sum(y_true == 0)),
        "macro_f1": f1_score(y_true, y_pred, average="macro", zero_division=0),
        "mcc": matthews_corrcoef(y_true, y_pred) if len(np.unique(y_true)) > 1 else np.nan,
        "balanced_acc": balanced_accuracy_score(y_true, y_pred),
    }
    # AUROC is undefined on a single-class fold; NaN is the honest value.
    if y_score is not None and len(np.unique(y_true)) > 1:
        out["auroc"] = roc_auc_score(y_true, y_score)
    else:
        out["auroc"] = np.nan
    return out


def summarize(per_fold, metrics=("macro_f1", "mcc", "auroc", "balanced_acc")):
    """Collapse per-fold rows into mean / worst / std per metric."""
    df = pd.DataFrame(per_fold)
    row = {}
    for m in metrics:
        vals = df[m].dropna().values
        if len(vals) == 0:
            row[f"mean_{m}"] = row[f"worst_{m}"] = row[f"std_{m}"] = np.nan
            continue
        row[f"mean_{m}"] = float(np.mean(vals))
        row[f"worst_{m}"] = float(np.min(vals))
        row[f"std_{m}"] = float(np.std(vals))
    row["n_folds"] = int(len(df))
    return row
