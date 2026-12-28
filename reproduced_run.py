# This code is Reproduced the RLS-ARX anomaly detector of Keipour, Mousaei & Scherer (ICRA 2019)
from __future__ import annotations
import argparse
import csv
from naavcontrol import DetectorConfig, run_flight, PAPER_REFERENCE
from naavcontrol.evaluate import classify_flight, detection_delay, summarize
from naavcontrol.synthetic import make_flight

def _fmt(x) -> str:
    return "  -  " if x is None else f"{x:6.2f}"

def evaluate_flights(flights, cfg):
    # Flights: iterable of (name, fault_type, t, signals, fault_time)
    rows, outcomes, delays = [], [], []
    for name, ftype, t, signals, fault_time in flights:
        res = run_flight(t, signals, cfg)
        outcome = classify_flight(res.first_alarm_time, fault_time)
        delay = detection_delay(res.first_alarm_time, fault_time)
        outcomes.append(outcome)
        delays.append(delay)
        rows.append({
            "flight": name, "fault_type": ftype, "fault_time_s": fault_time,
            "first_alarm_s": res.first_alarm_time, "alarm_pair": res.first_alarm_pair,
            "outcome": outcome, "delay_s": delay,
        })
        print(f"{name[:44]:44s} {ftype:10s} fault@{_fmt(fault_time)}  alarm@{_fmt(res.first_alarm_time)}"
              f"{outcome:5s} delay={_fmt(delay)}")
    return rows, summarize(outcomes, delays)

def print_summary(s, synthetic: bool) -> None:
    print("\n" + "=" * 70)
    if synthetic:
        print("SYNTHETIC SANITY CHECK - not paper results, not ALFA data")
    print(f"flights={s['flights']}  TP={s['TP']} FP={s['FP']} FN={s['FN']} TN={s['TN']}")
    ref = PAPER_REFERENCE
    print(f"{'metric':22s}{'ours':>10s}{'paper':>10s}")
    for key, label in [("precision", "precision"), ("recall", "recall"), ("accuracy", "accuracy")]:
        print(f"{label:22s}{s[key]*100:9.2f}%{ref[key]*100:9.2f}%")
    print(f"{'avg detection time (s)':22s}{s['avg_detection_time_s']:10.2f}{ref['avg_detection_time_s']:10.2f}")
    print(f"{'max detection time (s)':22s}{s['max_detection_time_s']:10.2f}{ref['max_detection_time_s']:10.2f}")
    print(f"recall 95% Wilson CI: [{s['recall_ci95_low']*100:.1f}%, {s['recall_ci95_high']*100:.1f}%]")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", help = "ALFA root folder (one sub-folder per flight)")
    ap.add_argument("--synthetic", type = int, default = 0, help = "run N synthetic flights (half faulty)")
    ap.add_argument("--inspect", help = "print columns/head of one CSV and exit")
    ap.add_argument("--out", help = "write per-flight results to this CSV")
    ap.add_argument("--z", type = float, default = 4.5, help = "Z-score threshold (paper: 4.5)")
    args = ap.parse_args()

    if args.inspect:
        from naavcontrol.alfa_loader import inspect_csv
        inspect_csv(args.inspect)
        return

    cfg = DetectorConfig(z_threshold=args.z)

    if args.synthetic:
        n = args.synthetic
        flights = []
        for i in range(n):
            faulty = i % 2 == 0
            t, sig, ft = make_flight(seed=i, fault_time=45.0 if faulty else None)
            flights.append((f"synthetic_{i:02d}", "gain_drop" if faulty else "none", t, sig, ft))
        rows, summary = evaluate_flights(flights, cfg)
        print_summary(summary, synthetic=True)
    elif args.data_dir:
        from naavcontrol.alfa_loader import iter_flights
        flights = ((f.name, f.fault_type, f.t, f.signals, f.fault_time) for f in iter_flights(args.data_dir))
        rows, summary = evaluate_flights(flights, cfg)
        print_summary(summary, synthetic=False)
    else:
        ap.error("give --data-dir, --synthetic N, or --inspect FILE")

    if args.out and rows:
        with open(args.out, "w", newline = "") as f:
            w = csv.DictWriter(f, fieldnames = list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {args.out}")


if __name__ == "__main__":
    main()