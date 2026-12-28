"""Download the runs that contain a focal-to-bilateral tonic-clonic (FBTC)
seizure and turn them into 10 s windows (5 s step) of features.

Usage: python features.py [cache_dir]
"""
import csv, io, json, os, sys, tempfile, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
import numpy as np
from scipy.ndimage import median_filter, uniform_filter1d
from scipy.signal import butter, find_peaks, resample_poly, sosfiltfilt
from edf import read_edf

BASE = "https://s3.amazonaws.com/openneuro.org"
WIN, STEP = 10.0, 5.0

def fetch(key):
    return urllib.request.urlopen(f"{BASE}/{key}", timeout=600).read()

def list_keys():
    ns, token, keys = "{http://s3.amazonaws.com/doc/2006-03-01/}", None, {}
    while True:
        url = f"{BASE}?list-type=2&prefix=ds005873/"
        if token:
            url += "&continuation-token=" + urllib.parse.quote(token)
        root = ET.fromstring(urllib.request.urlopen(url, timeout=60).read())
        for c in root.findall(ns + "Contents"):
            keys[c.find(ns + "Key").text] = int(c.find(ns + "Size").text)
        token = root.findtext(ns + "NextContinuationToken")
        if not token:
            return keys

def find_runs():
    """Runs with at least one FBTC seizure and all three non-EEG files."""
    keys = list_keys()
    event_keys = [k for k in keys if k.endswith("_events.tsv")]
    with ThreadPoolExecutor(16) as ex:
        texts = dict(zip(event_keys, ex.map(lambda k: fetch(k).decode(), event_keys)))
    runs = []
    for key, text in sorted(texts.items()):
        rows = list(csv.DictReader(io.StringIO(text), delimiter="\t"))
        if not any(r["eventType"] == "sz_foc_f2b" for r in rows):
            continue
        stem = key.replace("/eeg/", "/{m}/").replace("_events.tsv", "")
        files = {m: stem.format(m=m) + f"_{m}.edf" for m in ("ecg", "emg", "mov")}
        if not all(f in keys for f in files.values()):
            continue
        runs.append({"sub": key.split("/")[1], "name": key.split("/")[-1].replace("_events.tsv", ""),
                     "files": files,
                     "events": [[float(r["onset"]), float(r["duration"]), r["eventType"]]
                                for r in rows if r["eventType"].startswith("sz")]})
    return runs

def windows(x, fs, n):
    """Yield the n windows of signal x."""
    w = int(WIN * fs)
    for i in range(n):
        a = int(i * STEP * fs)
        yield x[a:a + w]

def bandpass(x, fs, lo, hi):
    sos = butter(4, [lo, min(hi, fs * 0.45)], "bandpass", fs=fs, output="sos")
    return sosfiltfilt(sos, x).astype(np.float32)

def vs_baseline(v):
    """Ratio to the median of the previous 5 minutes (causal)."""
    k = int(300 / STEP)
    base = median_filter(v, size=k, origin=(k - 1) // 2, mode="nearest")
    return v / (base + 1e-9)

def hr_features(ecg, fs, n):
    energy = uniform_filter1d(bandpass(ecg, fs, 5, 18) ** 2, int(0.12 * fs))
    local = uniform_filter1d(energy, int(8 * fs))
    peaks, _ = find_peaks(energy, distance=int(0.3 * fs))
    peaks = peaks[energy[peaks] > 1.5 * local[peaks]]
    t = peaks / fs
    rr = np.diff(t)
    good = (rr > 0.3) & (rr < 2.0)
    t, rr = t[1:][good], rr[good]
    out = np.full((n, 4), np.nan, np.float32)  # mean HR, max HR, RR sd, beats
    for i in range(n):
        a, b = np.searchsorted(t, [i * STEP, i * STEP + WIN])
        if b - a >= 3:
            r = rr[a:b]
            out[i] = 60 / r.mean(), 60 / r.min(), r.std(), b - a
    hr = np.where(np.isnan(out[:, 0]), np.nanmedian(out[:, 0]), out[:, 0])
    return np.column_stack([out, vs_baseline(hr), hr - np.roll(hr, 12)])

def emg_features(emg, fs, n):
    x = bandpass(emg, fs, 20, 110)
    rms, ll, zc = (np.zeros(n, np.float32) for _ in range(3))
    for i, w in enumerate(windows(x, fs, n)):
        rms[i] = np.sqrt(np.mean(w ** 2))
        ll[i] = np.mean(np.abs(np.diff(w)))
        zc[i] = np.mean(np.signbit(w[1:]) != np.signbit(w[:-1]))
    return np.column_stack([np.log(rms + 1e-6), vs_baseline(rms), np.log(ll + 1e-6), vs_baseline(ll), zc])

def motion_features(mov, n, kinds=("ACC", "GYR"), rate=None):
    """Chest module only (ECG/EMG Sensor Dot). `rate` downsamples from 25 Hz."""
    cols = []
    for kind in kinds:
        axes = [v for k, v in mov.items() if k.startswith("ECGEMG") and kind in k]
        fs = axes[0][1]
        xyz = np.stack([a[0] for a in axes])
        if rate:
            xyz = resample_poly(xyz, rate, int(fs), axis=1)
            fs = float(rate)
        mag = bandpass(np.sqrt((xyz ** 2).sum(0)), fs, 0.5, 11)
        sd, rng, p_low, p_mid = (np.zeros(n, np.float32) for _ in range(4))
        for i, w in enumerate(windows(mag, fs, n)):
            sd[i], rng[i] = w.std(), np.ptp(w)
            spec = np.abs(np.fft.rfft(w)) ** 2
            f = np.fft.rfftfreq(w.size, 1 / fs)
            total = spec.sum() + 1e-9
            p_low[i] = spec[(f >= 1) & (f < 3)].sum() / total
            p_mid[i] = spec[(f >= 3) & (f < 8)].sum() / total
        cols += [np.log(sd + 1e-6), vs_baseline(sd), np.log(rng + 1e-6), p_low, p_mid]
    return np.column_stack(cols)

def process(args):
    run, cache = args
    out = os.path.join(cache, run["name"] + ".npz")
    if os.path.exists(out):
        return run["name"]
    signals = {}
    with tempfile.TemporaryDirectory() as tmp:
        for m, key in run["files"].items():
            path = os.path.join(tmp, m + ".edf")
            with open(path, "wb") as f:
                f.write(fetch(key))
            signals[m] = read_edf(path)
    if not any(k.startswith("ECGEMG") and "GYR" in k for k in signals["mov"]):
        return run["name"] + " skipped: no chest gyroscope"
    ecg, fs_ecg = next(iter(signals["ecg"].values()))
    emg, fs_emg = next(iter(signals["emg"].values()))
    acc, fs_mov = next(v for k, v in signals["mov"].items() if k.startswith("ECGEMG"))
    seconds = min(ecg.size / fs_ecg, emg.size / fs_emg, acc.size / fs_mov)
    n = int((seconds - WIN) // STEP) + 1
    np.savez_compressed(out, hr=hr_features(ecg, fs_ecg, n).astype(np.float32),
                        emg=emg_features(emg, fs_emg, n).astype(np.float32),
                        motion=motion_features(signals["mov"], n).astype(np.float32),
                        acc10=motion_features(signals["mov"], n, ("ACC",), 10).astype(np.float32),
                        acc5=motion_features(signals["mov"], n, ("ACC",), 5).astype(np.float32))
    return run["name"]

if __name__ == "__main__":
    cache = sys.argv[1] if len(sys.argv) > 1 else "cache"
    os.makedirs(cache, exist_ok=True)
    runs = find_runs()
    with open(os.path.join(cache, "runs.json"), "w") as f:
        json.dump(runs, f)
    print(f"{len(runs)} runs, {len({r['sub'] for r in runs})} patients", flush=True)
    with ProcessPoolExecutor(2) as ex:
        for i, name in enumerate(ex.map(process, [(r, cache) for r in runs]), 1):
            print(i, name, flush=True)
