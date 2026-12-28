"""NAAVControl: RLS-based anomaly detection for autonomous aerial vehicles (reproduction)."""
from .rls_arx import RLSARX
from .detector import DetectorConfig, PairDetector, Welford, run_flight, DEFAULT_PAIRS
from .evaluate import classify_flight, summarize, wilson_interval, PAPER_REFERENCE

__all__ = [
    "RLSARX", "DetectorConfig", "PairDetector", "Welford", "run_flight", "DEFAULT_PAIRS",
    "classify_flight", "summarize", "wilson_interval", "PAPER_REFERENCE",
]