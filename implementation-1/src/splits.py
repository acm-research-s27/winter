"""Train/test splits for CLADE.

Two splits with the same interface, so the same training code can be
scored under both:

    random_split          - what the literature usually reports
    leave_one_lineage_out - what generalisation to a new lineage requires

The entire premise of CLADE is that these two disagree. Keeping them
behind one interface is what makes the comparison honest: the model,
features and hyperparameters are identical and only the split changes.

Implementation 2 (group DRO) reuses this file unchanged.
"""
import numpy as np
from sklearn.model_selection import StratifiedKFold


def random_split(y, groups=None, n_splits=5, seed=0):
    """Stratified k-fold ignoring lineage. Yields (name, train_idx, test_idx)."""
    skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    for i, (tr, te) in enumerate(skf.split(np.zeros(len(y)), y)):
        yield f"fold{i}", tr, te


def leave_one_lineage_out(y, groups, eligible=None, min_per_class=25):
    """Hold out one lineage at a time.

    `eligible` restricts which lineages are *scored*. Lineages too small
    or single-class still appear in training -- removing them would
    change the training distribution and confound the comparison -- they
    are simply never used as a test fold.
    """
    y = np.asarray(y)
    groups = np.asarray(groups)
    if eligible is None:
        from lineage import qualifying_lineages
        eligible = qualifying_lineages(y, groups, min_per_class)
    for g in eligible:
        te = np.where(groups == g)[0]
        tr = np.where(groups != g)[0]
        if len(te) == 0 or len(np.unique(y[tr])) < 2:
            continue
        yield g, tr, te


def grouped_inner_folds(y_tr, groups_tr, n_splits=3, seed=0):
    """Lineage-disjoint inner folds for hyperparameter tuning.

    Tuning on a random inner split leaks lineage information back in
    through the hyperparameters, which would undercut the outer
    leave-one-lineage-out result.
    """
    from sklearn.model_selection import GroupKFold

    n = min(n_splits, len(np.unique(groups_tr)))
    if n < 2:
        return []
    return list(GroupKFold(n_splits=n).split(np.zeros(len(y_tr)), y_tr, groups_tr))
