# Flight-level scoring, writen in a manner to reproduce the paper's arithmetic calculations
"""
The paper reports results for 22 flights: 17 with failures and 5 without.
Its reported counts imply TP = 15, FP = 2, FN = 2, and TN = 4.
One faulty flight contributes both a false positive and a false negative when the first alarm occurs before the failure.

The classification rule below is inferred from those counts. 
The paper points to the ALFA dataset paper for the precise metric definitions, so verify them before describing this as an exact reproduction.

For each flight, the rule uses the detector's first alarm:
    no failure:     alarm -> FP; no alarm -> TN
    failure:        no alarm -> FN
                    alarm before failure -> FP and FN
                    alarm at or after failure -> TP
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np

# Reported in the paper (Table I and Sec. V-C)
PAPER_REFERENCE = {
    "flights": 22,
    "precision": 0.8823,
    "recall": 0.8823,
    "accuracy": 0.8636,
    "avg_detection_time_s": 2.02,
    "max_detection_time_s": 5.6,
}


def classify_flight(first_alarm: Optional[float], fault_time: Optional[float]) -> str:
    if fault_time is None:
        return "FP" if first_alarm is not None else "TN"
    if first_alarm is None:
        return "FN"
    if first_alarm < fault_time:
        return "FP+FN"
    return "TP"


def detection_delay(first_alarm: Optional[float], fault_time: Optional[float]) -> Optional[float]:
    if first_alarm is None or fault_time is None or first_alarm < fault_time:
        return None
    return first_alarm - fault_time


def confusion_counts(outcomes: Iterable[str]) -> Dict[str, int]:
    tp = fp = fn = tn = 0
    for o in outcomes:
        if o == "TP":
            tp += 1
        elif o == "FP":
            fp += 1
        elif o == "FN":
            fn += 1
        elif o == "TN":
            tn += 1
        elif o == "FP+FN":
            fp += 1
            fn += 1
        else:
            raise ValueError(f"Unknown outcome {o!r}")
    return {"TP": tp, "FP": fp, "FN": fn, "TN": tn}


def wilson_interval(successes: int, trials: int, z: float = 1.96) -> Tuple[float, float]:
    # 95% Wilson score interval for a binomial proportion
    if trials == 0:
        return (float("nan"), float("nan"))
    p = successes / trials
    denom = 1 + z * z / trials
    centre = (p + z * z / (2 * trials)) / denom
    half = z * np.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / denom
    return (float(centre - half), float(centre + half))


def summarize(outcomes: List[str], delays: List[Optional[float]]) -> Dict[str, float]:
    c = confusion_counts(outcomes)
    n_flights = len(outcomes)
    tp, fp, fn, tn = c["TP"], c["FP"], c["FN"], c["TN"]
    precision = tp / (tp + fp) if (tp + fp) else float("nan")
    recall = tp / (tp + fn) if (tp + fn) else float("nan")
    accuracy = (tp + tn) / n_flights if n_flights else float("nan")
    d = np.array([x for x in delays if x is not None], dtype=float)
    lo, hi = wilson_interval(tp, tp + fn)
    return {
        **c,
        "flights": n_flights,
        "precision": precision,
        "recall": recall,
        "recall_ci95_low": lo,
        "recall_ci95_high": hi,
        "accuracy": accuracy,
        "avg_detection_time_s": float(d.mean()) if d.size else float("nan"),
        "max_detection_time_s": float(d.max()) if d.size else float("nan"),
    }