mport numpy as np

from naavcontrol import RLSARX, Welford, DetectorConfig, run_flight
from naavcontrol.evaluate import classify_flight, confusion_counts, summarize, wilson_interval
from naavcontrol.synthetic import make_flight


def test_rls_recovers_known_arx():
    """
    y_k = 0.7 y_{k-1} + 0.3 u_k  -->  theta[0] = a1 = -0.7, theta[na] = b0 = 0.3
    na = 1, nb = 0 on purpose: a higher-order ARX on a noiseless first-order system has a common
    factor, so its parameters are not unique, and thus would not converge to the true values.
    """
    rng = np.random.default_rng(0)
    u = rng.normal(size=2000)
    y = np.zeros_like(u)
    for k in range(1, len(u)):
        y[k] = 0.7 * y[k - 1] + 0.3 * u[k]
    m = RLSARX(na=1, nb=0)
    for k in range(len(u)):
        m.update(u[k], y[k])
    assert abs(m.theta[0] - (-0.7)) < 1e-3
    assert abs(m.theta[1] - 0.3) < 1e-3


def test_welford_matches_numpy():
    x = np.random.default_rng(1).normal(2.0, 3.0, 500)
    w = Welford()
    for v in x:
        w.update(v)
    assert abs(w.variance - np.var(x)) < 1e-9


def test_scoring_reproduces_paper_numbers():
    # 15 TP, 1 FN, 1 early alarm (FP+FN), 1 FP, 4 TN  -> TP15 FP2 FN2 TN4
    outcomes = ["TP"] * 15 + ["FN"] + ["FP+FN"] + ["FP"] + ["TN"] * 4
    assert len(outcomes) == 22
    assert confusion_counts(outcomes) == {"TP": 15, "FP": 2, "FN": 2, "TN": 4}
    s = summarize(outcomes, [])
    assert abs(s["precision"] - 15 / 17) < 1e-12   # 88.23%
    assert abs(s["recall"] - 15 / 17) < 1e-12
    assert round(s["accuracy"] * 100, 2) == 86.36


def test_classify_rules():
    assert classify_flight(None, None) == "TN"
    assert classify_flight(10.0, None) == "FP"
    assert classify_flight(None, 30.0) == "FN"
    assert classify_flight(20.0, 30.0) == "FP+FN"
    assert classify_flight(31.0, 30.0) == "TP"


def test_wilson_interval_15_of_17():
    lo, hi = wilson_interval(15, 17)
    assert 0.63 < lo < 0.70 and 0.94 < hi < 0.99


def test_synthetic_no_false_alarm_and_fault_detected():
    cfg = DetectorConfig()
    t, sig, _ = make_flight(seed=0, fault_time=None)
    assert run_flight(t, sig, cfg).first_alarm_time is None

    t, sig, ft = make_flight(seed=1, fault_time=45.0)
    res = run_flight(t, sig, cfg)
    assert res.first_alarm_time is not None
    assert res.first_alarm_time >= ft
    assert res.first_alarm_time - ft < 5.0