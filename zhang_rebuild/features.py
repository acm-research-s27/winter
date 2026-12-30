"""Zhang et al. 2024 (arXiv:2403.13066) non-EEG features on SeizeIT2.

EMG (deltoid): 20 Hz high-pass, 2 s windows with 50% overlap, 7 features (Table 1).
ACC (upper back Sensor Dot): 2 Hz high-pass per axis plus an RMS channel,
2 s windows with 50% overlap, 13 features per channel (Table 1).

Usage: python features.py [cache_dir] [time_budget_seconds]
Re-run until it says ALL DONE. Finished recordings are skipped.
"""
import csv, ctypes, io, json, os, subprocess, sys, tempfile, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from scipy.signal import butter, sosfiltfilt
from scipy.stats import kurtosis, skew
from edf import read_edf

BASE = "https://s3.amazonaws.com/openneuro.org"
WIN_S, STEP_S = 2.0, 1.0

def fetch(key):
    for attempt in range(3):
        try:
            return urllib.request.urlopen(f"{BASE}/{key}", timeout=120).read()
        except Exception:
            if attempt == 2:
                raise

def list_keys():
    ns, token, keys = "{http://s3.amazonaws.com/doc/2006-03-01/}", None, set()
    while True:
        url = f"{BASE}?list-type=2&prefix=ds005873/"
        if token:
            url += "&continuation-token=" + urllib.parse.quote(token)
        root = ET.fromstring(urllib.request.urlopen(url, timeout=60).read())
        keys.update(c.find(ns + "Key").text for c in root.findall(ns + "Contents"))
        token = root.findtext(ns + "NextContinuationToken")
        if not token:
            return keys

def find_runs():
    """Every recording of every patient who has at least one tonic-clonic
    (FBTC) seizure in a recording with EEG, ECG, EMG and movement files."""
    keys = list_keys()
    event_keys = sorted(k for k in keys if k.endswith("_events.tsv"))
    with ThreadPoolExecutor(32) as ex:
        texts = dict(zip(event_keys, ex.map(lambda k: fetch(k).decode(), event_keys)))
    runs = []
    for key in event_keys:
        rows = list(csv.DictReader(io.StringIO(texts[key]), delimiter="\t"))
        stem = key.replace("/eeg/", "/{m}/").replace("_events.tsv", "")
        files = {m: stem.format(m=m) + f"_{m}.edf" for m in ("ecg", "emg", "mov", "eeg")}
        runs.append({"sub": key.split("/")[1], "name": key.split("/")[-1][:-11], "files": files,
                     "complete": all(f in keys for f in files.values()),
                     "usable": files["emg"] in keys and files["mov"] in keys,
                     "events": [[float(r["onset"]), float(r["duration"]), r["eventType"]]
                                for r in rows if r["eventType"].startswith("sz")]})
    cohort = {r["sub"] for r in runs if r["complete"] and any(e[2] == "sz_foc_f2b" for e in r["events"])}
    return [r for r in runs if r["sub"] in cohort and r["usable"]]

# ---------------------------------------------------------------- EMG features
def build_fuzzy():
    """Compile fuzzyen.c (needs gcc); fuzzy entropy is too slow in pure Python."""
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fuzzyen.c")
    lib = os.path.join(tempfile.gettempdir(), "aura_fuzzyen.so")
    if not os.path.exists(lib) or os.path.getmtime(lib) < os.path.getmtime(src):
        subprocess.check_call(["gcc", "-O3", "-march=native", "-ffast-math", "-fopenmp",
                               "-fPIC", "-shared", src, "-o", lib, "-lm"])
    f = ctypes.CDLL(lib).fuzzy_entropy_windows
    f.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
    return f

def emg_windows(x, w, step, n, wamp_uv=10.0):
    """ZCR, Wilson amplitude, mean and median |x|, SD, cumulative residual
    entropy of |x|, fuzzy entropy."""
    out = np.empty((n, 7), np.float32)
    view = np.lib.stride_tricks.sliding_window_view(x, w)[::step][:n]
    p = np.arange(w - 1, 0, -1) / w          # P(|X| > i-th smallest value)
    weight = (-p * np.log(p)).astype(np.float32)
    for a in range(0, n, 4096):
        s = view[a:a + 4096]
        o = out[a:a + 4096]
        v = np.sort(np.abs(s), axis=1)
        o[:, 0] = ((s[:, 1:] < 0) != (s[:, :-1] < 0)).mean(1)
        o[:, 1] = (np.abs(np.diff(s, axis=1)) > wamp_uv).sum(1)
        o[:, 2] = v.mean(1)
        o[:, 3] = 0.5 * (v[:, (w - 1) // 2] + v[:, w // 2])
        o[:, 4] = s.std(1)
        o[:, 5] = np.diff(v, axis=1) @ weight
    fz = np.empty(n, np.float32)
    FUZZY(x.ctypes.data, w, step, n, fz.ctypes.data)
    out[:, 6] = fz
    return out

FUZZY = build_fuzzy()

# ---------------------------------------------------------------- ACC features
def acc_windows(axes, fs, n):
    sos = butter(4, 2.0, "highpass", fs=fs, output="sos")
    f = np.stack([sosfiltfilt(sos, a.astype(np.float64)) for a in axes])
    f = np.vstack([f, np.sqrt((f ** 2).mean(0))])          # fourth channel: RMS of x, y, z
    w, step = int(WIN_S * fs), int(STEP_S * fs)
    out = []
    for c in f:
        s = np.lib.stride_tricks.sliding_window_view(c, w)[::step][:n]
        a = np.abs(s)
        q75, q25 = np.percentile(s, [75, 25], axis=1)
        d = (s[:, 1:] - s[:, :-1]) / np.sqrt(2)
        u = (s[:, 1:] + s[:, :-1]) / np.sqrt(2)
        sd1, sd2 = d.std(1), u.std(1)
        # complex correlation measure: area swept by three successive Poincare points
        x0, x1, x2, x3 = s[:, :-3], s[:, 1:-2], s[:, 2:-1], s[:, 3:]
        area = 0.5 * np.abs(x0 * (x2 - x3) + x1 * (x3 - x1) + x2 * (x1 - x2))
        ccm = area[:, :-1].sum(1) / (np.pi * sd1 * sd2 * (w - 3) + 1e-12)
        flat = s.std(1) < 1e-9
        with np.errstate(all="ignore"):
            k = np.where(flat, 0, kurtosis(s, axis=1))
            sk = np.where(flat, 0, skew(s, axis=1))
        zcr = (np.signbit(s[:, 1:]) != np.signbit(s[:, :-1])).mean(1)
        out += [q75 - q25, s.std(1), k, sk, zcr, a.max(1), a.mean(1), np.median(a, axis=1),
                (s ** 2).mean(1), sd1, sd2, sd1 / (sd2 + 1e-12), ccm]
    return np.nan_to_num(np.column_stack(out)).astype(np.float32)

# ---------------------------------------------------------------- per recording
def load(run, m):
    with tempfile.NamedTemporaryFile(suffix=".edf") as f:
        f.write(fetch(run["files"][m])); f.flush()
        return read_edf(f.name)

def process(run, emg_sig, mov, cache):
    emg, fs_emg = next(iter(emg_sig.values()))
    names = ("EEG SD ACC X", "EEG SD ACC Y", "EEG SD ACC Z")   # upper-back module
    if not all(k in mov for k in names):                        # modality missing: leave out
        return np.zeros((0, 7), np.float32), np.zeros((0, 52), np.float32)
    axes = [mov[k] for k in names]
    fs_acc = axes[0][1]
    seconds = min(emg.size / fs_emg, axes[0][0].size / fs_acc)
    n = int((seconds - WIN_S) // STEP_S) + 1
    if n < 30:
        return np.zeros((0, 7), np.float32), np.zeros((0, 52), np.float32)
    sos = butter(4, 20.0, "highpass", fs=fs_emg, output="sos")
    x = sosfiltfilt(sos, emg).astype(np.float32)
    e = emg_windows(x, int(WIN_S * fs_emg), int(STEP_S * fs_emg), n, 10.0)
    a = acc_windows([v[0] for v in axes], fs_acc, n)
    return np.nan_to_num(e), a

def main(cache, budget=1e12):
    os.makedirs(cache, exist_ok=True)
    start = time.time()
    index = os.path.join(cache, "runs.json")
    if not os.path.exists(index):
        json.dump(find_runs(), open(index, "w"))
    runs = json.load(open(index))
    todo = [r for r in runs if not os.path.exists(os.path.join(cache, r["name"] + ".npz"))]
    longest = 0
    with ThreadPoolExecutor(10) as ex:
        queue = []
        def submit():
            if todo:
                r = todo.pop(0)
                queue.append((r, ex.submit(load, r, "emg"), ex.submit(load, r, "mov")))
        for _ in range(3):
            submit()
        while queue and time.time() - start + longest < budget:
            r, fe, fm = queue.pop(0)
            t = time.time()
            try:
                e, a = process(r, fe.result(), fm.result(), cache)
                tmp = os.path.join(cache, "tmp_" + r["name"] + ".npz")
                np.savez(tmp, emg=e, acc=a)
                os.replace(tmp, os.path.join(cache, r["name"] + ".npz"))
            except Exception as err:
                print("FAILED", r["name"], type(err).__name__, err, flush=True)
            longest = max(longest, time.time() - t)
            submit()
        ex.shutdown(cancel_futures=True)
    done = sum(os.path.exists(os.path.join(cache, r["name"] + ".npz")) for r in runs)
    print(f"{done}/{len(runs)} recordings" + (" ALL DONE" if done == len(runs) else ""), flush=True)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "cache", float(sys.argv[2]) if len(sys.argv) > 2 else 1e12)
