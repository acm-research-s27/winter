# Streaming anomaly detector: RLS-ARX prediction error + online Z-score.
"""
Reimplements Sec. IV-B (model stability check), Sec. IV-C (Welford variance and
Z-score criterion) and Sec. V-B (settings) of Keipour, Mousaei, Scherer, ICRA 2019.

Values taken from the paper:
  * Z-score threshold 4.5
  * ~25 Hz sampling, model needs >= 8 s (200 samples) before it can be stable
  * model considered stable when ||L(k) e(k)||_inf < eps "for some time"
  * variance accumulation starts only once the model is stable
  * anomalies are flagged only after the variance has also stabilised
  * input/output pairs: commanded roll/pitch -> measured roll/pitch, and
    commanded roll/pitch -> roll/pitch error (measured - commanded)

NOT SPECIFIED IN THE PAPER TEXT (our choices, all in DetectorConfig, all tunable):
  * eps, and how long "for some time" is
  * what counts as a "stable" variance
  * na, nb, covariance initialisation
  * How results from the four signal pairs are combined (here: alarm if ANY pair flags;
    the paper's Fig. 5/6 discussion implies a union, but this is an inference)
  * Whether the variance keeps updating after an alarm (here: yes)
  * The Z-score uses |e| / sigma with a zero-mean assumption (the paper's Fig. 3)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional, Sequence, Tuple

import numpy as np

from .rls_arx import RLSARX


class Welford:
    #Online mean/variance (paper Eq. 8)

    def __init__(self):
        self.n = 0
        self.mean = 0.0
        self.m2 = 0.0

    def update(self, x: float) -> None:
        self.n += 1
        delta = x - self.mean
        self.mean += delta / self.n
        self.m2 += delta * (x - self.mean)   # M2_n = M2_{n-1} + (x_n - mean_{n-1})(x_n - mean_n)

    @property
    def variance(self) -> float:
        """Population variance sigma_n^2 = M2_n / n (Eq. 8)."""
        return self.m2 / self.n if self.n > 0 else 0.0

    @property
    def std(self) -> float:
        return float(np.sqrt(self.variance))


@dataclass
class DetectorConfig:
    # ARX / RLS (orders and init NOT in the paper text) ---
    na: int = 2
    nb: int = 2
    init_cov: float = 1e4
    forgetting: float = 1.0          # 1.0 == the paper's printed equations
    # --- detection (from the paper) ---
    z_threshold: float = 4.5
    sample_rate_hz: float = 25.0
    min_model_seconds: float = 8.0   # "at least 8 seconds (200 samples)"
    # --- stability checks (NOT in the paper text) ---
    # 1e-3 never became 'stable' in time on the synthetic flights; 3e-3 is the smallest value of
    # {1e-3,3e-3,1e-2,3e-2} that worked there. This is a SYNTHETIC-ONLY choice: re-check on ALFA.
    model_eps: float = 3e-3
    model_stable_steps: int = 25
    var_rel_tol: float = 0.01
    var_stable_steps: int = 25

    @property
    def min_model_samples(self) -> int:
        return int(round(self.min_model_seconds * self.sample_rate_hz))


@dataclass
class StepResult:
    error: float
    z: float                 # NaN until the variance is stable
    flag: bool
    model_stable: bool
    var_stable: bool


class PairDetector:
    """Detector for ONE input/output signal pair."""

    def __init__(self, cfg: Optional[DetectorConfig] = None):
        self.cfg = cfg or DetectorConfig()
        c = self.cfg
        self.model = RLSARX(c.na, c.nb, c.init_cov, c.forgetting)
        self.var = Welford()
        self.k = 0
        self.model_stable = False
        self.var_stable = False
        self._model_calm = 0
        self._var_calm = 0

    def step(self, u: float, y: float) -> StepResult:
        c = self.cfg
        e, gain = self.model.update(u, y)
        self.k += 1
        z, flag = float("nan"), False

        if not self.model_stable:
            # Sec. IV-B: stable if ||L(k) e(k)||_inf < eps for some time. Latched once true
            # (a later fault must not un-stabilise the model and silence the detector).
            update_size = float(np.max(np.abs(gain * e)))
            self._model_calm = self._model_calm + 1 if update_size < c.model_eps else 0
            if self.k >= c.min_model_samples and self._model_calm >= c.model_stable_steps:
                self.model_stable = True
        else:
            # Sec. IV-C: variance accumulated only after the model is stable.
            sigma_before = self.var.std
            if self.var_stable and sigma_before > 0.0:
                z = abs(e) / sigma_before        # Score against variance BEFORE this sample
                flag = z > c.z_threshold
            self.var.update(e)
            if not self.var_stable:
                sigma_after = self.var.std
                if sigma_before > 0.0 and abs(sigma_after - sigma_before) / sigma_before < c.var_rel_tol:
                    self._var_calm += 1
                else:
                    self._var_calm = 0
                if self._var_calm >= c.var_stable_steps:
                    self.var_stable = True

        return StepResult(e, z, flag, self.model_stable, self.var_stable)


# (pair name, input signal key, output signal key). Roll-error pair: input u_roll, output y_roll - u_roll.
DEFAULT_PAIRS: Tuple[Tuple[str, str, str], ...] = (
    ("roll", "roll_cmd", "roll_meas"),
    ("roll_err", "roll_cmd", "roll_err"),
    ("pitch", "pitch_cmd", "pitch_meas"),
    ("pitch_err", "pitch_cmd", "pitch_err"),
)


@dataclass
class FlightResult:
    t: np.ndarray
    z: Dict[str, np.ndarray]
    flags: Dict[str, np.ndarray]
    any_flag: np.ndarray
    first_alarm_time: Optional[float]
    first_alarm_pair: Optional[str]


def run_flight(t: np.ndarray, signals: Dict[str, np.ndarray],
               cfg: Optional[DetectorConfig] = None,
               pairs: Sequence[Tuple[str, str, str]] = DEFAULT_PAIRS) -> FlightResult:
    # Run every signal pair through its own detector, sample by sample
    cfg = cfg or DetectorConfig()
    n = len(t)
    detectors = {name: PairDetector(cfg) for name, _, _ in pairs}
    z = {name: np.full(n, np.nan) for name, _, _ in pairs}
    flags = {name: np.zeros(n, dtype=bool) for name, _, _ in pairs}

    for k in range(n):
        for name, u_key, y_key in pairs:
            r = detectors[name].step(float(signals[u_key][k]), float(signals[y_key][k]))
            z[name][k] = r.z
            flags[name][k] = r.flag

    any_flag = np.zeros(n, dtype=bool)
    for f in flags.values():
        any_flag |= f

    first_time, first_pair = None, None
    if any_flag.any():
        idx = int(np.argmax(any_flag))
        first_time = float(t[idx])
        first_pair = next(name for name, _, _ in pairs if flags[name][idx])
    return FlightResult(np.asarray(t), z, flags, any_flag, first_time, first_pair)