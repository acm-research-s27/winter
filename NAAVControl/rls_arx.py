# Recursive Least Squares (RLS) estimation of an ARX model
"""
This module implements the ARX model and RLS updates described in Sections
IV-A and IV-B of Keipour, Mousaei, and Scherer's ICRA 2019 paper.

The model is normalized so that a_0 = 1:

    y_k = -a_1*y_{k-1} - ... - a_na*y_{k-na} + b_0*u_k + ... + b_nb*u_{k-nb} + n_k

The regressor is phi_k = [-y_{k-1}, ..., -y_{k-na}, u_k, ..., u_{k-nb}],
and the parameter vector is theta = [a_1, ..., a_na, b_0, ..., b_nb].

The paper does not specify the model orders or the exact initial covariance value.
Those choices are documented in DetectorConfig (detector.py). 
Its printed RLS equations omit a forgetting factor, so forgetting = 1.0 matches them; smaller values are an optional extension.
"""
from __future__ import annotations

import numpy as np


def _shift(history: np.ndarray, new_value: float) -> np.ndarray:
    # Push new_value to the front of history, thus dropping the oldest entry
    if history.size == 0:
        return history
    return np.concatenate(([new_value], history[:-1]))


class RLSARX:
    """Online ARX estimator for one input/output signal pair."""

    def __init__(self, na: int = 2, nb: int = 2, init_cov: float = 1e4,
                 forgetting: float = 1.0):
        if na < 1 or nb < 0:
            raise ValueError("Require na >= 1 and nb >= 0.")
        if not 0.0 < forgetting <= 1.0:
            raise ValueError("forgetting must be in (0, 1].")
        self.na, self.nb = na, nb
        self.n_params = na + nb + 1
        self.forgetting = forgetting
        self.theta = np.zeros(self.n_params)               # Theta initialised to zeros to match the paper
        self.C = np.eye(self.n_params) * init_cov          # C set to a diagonal matrix with very large values
        self.y_hist = np.zeros(na)                         # y_{k-1}, ..., y_{k-na}
        self.u_hist = np.zeros(nb)                         # u_{k-1}, ..., u_{k-nb}
        self.n_updates = 0

    def regressor(self, u_k: float) -> np.ndarray:
        # phi(k): the stacked past outputs (negated), current input, and past inputs
        return np.concatenate((-self.y_hist, [u_k], self.u_hist))

    def predict(self, u_k: float) -> float:
        # Predicted output  y_hat(k) = phi(k)^T theta(k-1)
        return float(self.regressor(u_k) @ self.theta)

    def update(self, u_k: float, y_k: float):
        # One RLS step. Returns (prediction error e_k, gain vector L_k)
        phi = self.regressor(u_k)
        e = float(y_k - phi @ self.theta)                      # Eq. (4) error term
        c_phi = self.C @ phi
        gain = c_phi / (self.forgetting + phi @ c_phi)         # Eq. (5) gain matrix (vector)
        self.theta = self.theta + gain * e                     # Eq. (6) parameter update
        self.C = (self.C - np.outer(gain, phi @ self.C)) / self.forgetting  # Eq. (7)
        self.C = 0.5 * (self.C + self.C.T)                     # Keeps the value of C symmetric (numerics only)
        self.y_hist = _shift(self.y_hist, y_k)
        self.u_hist = _shift(self.u_hist, u_k)
        self.n_updates += 1