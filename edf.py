"""Tiny EDF reader (numpy only), enough for the SeizeIT2 wearable files."""
import numpy as np

def read_edf(path):
    """Return {channel label: (signal, sampling rate in Hz)}."""
    with open(path, "rb") as f:
        head = f.read(256)
        n_records = int(head[236:244])
        record_s = float(head[244:252])
        ns = int(head[252:256])
        sig = f.read(256 * ns)
        def field(offset, width):
            start = offset * ns
            return [sig[start + i * width:start + (i + 1) * width].decode("latin1").strip() for i in range(ns)]
        labels = field(0, 16)
        pmin, pmax = (np.array(field(o, 8), float) for o in (104, 112))
        dmin, dmax = (np.array(field(o, 8), float) for o in (120, 128))
        spr = np.array(field(216, 8), int)
        data = np.fromfile(f, dtype="<i2")
    per_record = spr.sum()
    n_records = min(n_records, data.size // per_record) if n_records > 0 else data.size // per_record
    data = data[:n_records * per_record].reshape(n_records, per_record)
    out, col = {}, 0
    for i, name in enumerate(labels):
        if "Annotations" not in name:
            gain = (pmax[i] - pmin[i]) / (dmax[i] - dmin[i])
            x = (data[:, col:col + spr[i]].ravel() - dmin[i]) * gain + pmin[i]
            out[name] = (x.astype(np.float32), spr[i] / record_s)
        col += spr[i]
    return out
