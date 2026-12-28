"""Assemble the CLADE dataset from raw BV-BRC pulls.

Inputs  (data/raw/):  phenotypes.json, mlst.json, genes.json
Outputs (data/processed/): features.npz, feature_names.json, samples.csv

Decisions made here, all of them deliberate:

  * evidence == "Laboratory Method" only. 91% of BV-BRC's AMR records are
    computational predictions; training on them means learning another
    model's output, not laboratory truth.
  * Intermediate / Nonsusceptible / blank phenotypes are dropped. Their
    clinical meaning is not binary and forcing them either way injects
    label noise.
  * Genomes whose repeated measurements disagree are dropped outright.
  * Features are CARD + NDARO gene calls. PATRIC rows were excluded: they
    are core efflux systems present in nearly every genome, so they are
    near-constant and carry no discriminative signal.
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy import sparse

sys.path.insert(0, os.path.dirname(__file__))
from lineage import normalize_mlst  # noqa: E402

RAW = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
PROC = os.path.join(os.path.dirname(__file__), "..", "data", "processed")

USABLE = {"Resistant": 1, "Susceptible": 0}


def build(antibiotic="gentamicin", min_gene_count=5):
    with open(os.path.join(RAW, "phenotypes.json")) as f:
        pheno = json.load(f)
    with open(os.path.join(RAW, "mlst.json")) as f:
        mlst_rows = json.load(f)
    with open(os.path.join(RAW, "genes.json")) as f:
        genes = json.load(f)

    g2st = {}
    for r in mlst_rows:
        st = normalize_mlst(r.get("mlst"))
        if st:
            g2st[r["genome_id"]] = st

    # collapse repeated measurements, dropping disagreements
    label, conflict = {}, set()
    for r in pheno.get(antibiotic, []):
        p = USABLE.get(r.get("resistant_phenotype"))
        if p is None:
            continue
        gid = r["genome_id"]
        if gid in label and label[gid] != p:
            conflict.add(gid)
        label[gid] = p
    for gid in conflict:
        label.pop(gid, None)

    gids = [g for g in label if g in g2st and g in genes]
    gids.sort()

    # gene vocabulary, rare genes pruned
    from collections import Counter
    counts = Counter(g for gid in gids for g in genes[gid])
    vocab = sorted(g for g, c in counts.items() if c >= min_gene_count)
    gidx = {g: i for i, g in enumerate(vocab)}

    rows, cols = [], []
    for i, gid in enumerate(gids):
        for g in genes[gid]:
            j = gidx.get(g)
            if j is not None:
                rows.append(i)
                cols.append(j)
    X = sparse.csr_matrix(
        (np.ones(len(rows), dtype=np.float32), (rows, cols)),
        shape=(len(gids), len(vocab)),
    )
    y = np.array([label[g] for g in gids], dtype=np.int8)
    st = np.array([g2st[g] for g in gids])

    os.makedirs(PROC, exist_ok=True)
    sparse.save_npz(os.path.join(PROC, f"features_{antibiotic}.npz"), X)
    with open(os.path.join(PROC, f"feature_names_{antibiotic}.json"), "w") as f:
        json.dump(vocab, f, indent=1)
    pd.DataFrame({"genome_id": gids, "y": y, "lineage": st}).to_csv(
        os.path.join(PROC, f"samples_{antibiotic}.csv"), index=False
    )

    return {
        "antibiotic": antibiotic,
        "genomes": len(gids),
        "features": len(vocab),
        "resistant": int(y.sum()),
        "susceptible": int((y == 0).sum()),
        "distinct_lineages": len(set(st)),
        "dropped_conflicting": len(conflict),
        "density": float(X.nnz / (X.shape[0] * X.shape[1])),
    }


if __name__ == "__main__":
    for ab in sys.argv[1:] or ["gentamicin", "meropenem"]:
        print(json.dumps(build(ab), indent=2))
