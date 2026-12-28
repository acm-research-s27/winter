# Generates synthetic flights for checking the detector
"""
These signals are not ALFA data, so results on them should not be compared with the paper. 
They provide a simple end-to-end check and show how the detector responds to a sudden change in the relationship between commands and measured angles.

The model uses a first-order lag between commanded and measured angles.
At the specified fault time, the response gain changes to represent a degraded actuator.
"""
from __future__ import annotations

from typing import Dict, Optional, Tuple

import numpy as np


def _command(rng: np.random.Generator, n: int, fs: float, amp: float) -> np.ndarray:
    # Piecewise-constant random steps every 3-6 s, lightly smoothed (keeps the system excited)
    u = np.zeros(n)
    k = 0
    while k < n:
        hold = int(rng.uniform(3.0, 6.0) * fs)
        u[k:k + hold] = rng.uniform(-amp, amp)
        k += hold
    kernel = np.ones(5) / 5.0
    return np.convolve(u, kernel, mode="same")


def _response(u: np.ndarray, rng: np.random.Generator, fault_idx: Optional[int],
              fault_gain: float, noise: float, lag: float = 0.85) -> np.ndarray:
    y = np.zeros_like(u)
    for k in range(1, len(u)):
        gain = fault_gain if (fault_idx is not None and k >= fault_idx) else 1.0
        y[k] = lag * y[k - 1] + (1.0 - lag) * gain * u[k - 1] + rng.normal(0.0, noise)
    return y


def make_flight(seed: int, duration_s: float = 90.0, fs: float = 25.0,
                fault_time: Optional[float] = None, fault_gain: float = 0.3,
                noise: float = 0.002) -> Tuple[np.ndarray, Dict[str, np.ndarray], Optional[float]]:
    rng = np.random.default_rng(seed)
    n = int(duration_s * fs)
    t = np.arange(n) / fs
    fault_idx = None if fault_time is None else int(fault_time * fs)

    roll_cmd = _command(rng, n, fs, amp = 0.35)
    pitch_cmd = _command(rng, n, fs, amp = 0.15)
    roll_meas = _response(roll_cmd, rng, fault_idx, fault_gain, noise)
    pitch_meas = _response(pitch_cmd, rng, None, 1.0, noise)   # fault affects roll only

    signals = {
        "roll_cmd": roll_cmd,
        "roll_meas": roll_meas,
        "roll_err": roll_meas - roll_cmd,
        "pitch_cmd": pitch_cmd,
        "pitch_meas": pitch_meas,
        "pitch_err": pitch_meas - pitch_cmd,
    }
    return t, signals, fault_time

