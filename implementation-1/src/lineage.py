"""Lineage handling for CLADE.

The only non-obvious thing in this file is `normalize_mlst`.

BV-BRC stores the same multi-locus sequence type under two different
prefixes in the `genome.mlst` field:

    MLST.klebsiella.11            (5029 genomes)
    MLST.Klebsiella_pneumoniae.11 (1257 genomes)

Both mean sequence type 11. If they are not merged, ST11 -- the single
largest K. pneumoniae lineage -- is silently split into two smaller
lineages, which quietly corrupts any lineage-aware split. Nothing in the
field name or the API schema warns you about this.
"""
import re

_MLST_RE = re.compile(
    r"^MLST\.(?:klebsiella|Klebsiella_pneumoniae)\.(.+)$", re.IGNORECASE
)


def normalize_mlst(value):
    """'MLST.klebsiella.11' / 'MLST.Klebsiella_pneumoniae.11' -> 'ST11'.

    Returns None for missing or unrecognised values so callers can drop
    those genomes explicitly rather than inventing a lineage for them.
    """
    if not value:
        return None
    m = _MLST_RE.match(str(value))
    if not m:
        return None
    st = m.group(1).strip()
    # BV-BRC writes "-" for untypeable isolates. These are NOT a lineage:
    # treating them as one pools genomes of unrelated ancestry into a single
    # fold, which both inflates that fold's score and hides real variation.
    if st in ("-", "", "unknown", "NA"):
        return None
    return "ST" + st


def qualifying_lineages(labels, lineages, min_per_class=25):
    """Lineages with at least `min_per_class` genomes in BOTH classes.

    A lineage that is all-resistant or all-susceptible cannot serve as a
    held-out fold: AUROC is undefined and F1 degenerates, so such folds
    must be excluded from evaluation rather than scored as zero.
    """
    from collections import defaultdict

    counts = defaultdict(lambda: [0, 0])
    for y, g in zip(labels, lineages):
        counts[g][int(y)] += 1
    return sorted(
        g for g, (n_s, n_r) in counts.items()
        if n_s >= min_per_class and n_r >= min_per_class
    )
