# Loader for ALFA flight sequences (CSV export)
"""
The expected column names and folder layout in LoaderConfig are assumptions and
have not yet been checked against the dataset. 

The loader assumes one folder per flight, with separate roll and pitch CSVs and an optional failure-status CSV. It uses the roll and pitch command and measurement columns to build the signals expected by run_flight().
Failure onset is taken as the first non-zero value in a failure-status file, and the fault type is inferred from the folder name.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterator, Optional

import numpy as np
import pandas as pd


@dataclass
# All of these LoaderConfigs are guesses
class LoaderConfig:
    roll_glob: str = "*nav_info-roll*.csv"        
    pitch_glob: str = "*nav_info-pitch*.csv"      
    failure_glob: str = "*failure_status*.csv"    
    time_col: str = "%time"                       
    cmd_col: str = "field.commanded"              
    meas_col: str = "field.measured"             
    failure_col: str = "field.data"               
    time_in_ns: bool = True                       


@dataclass
class Flight:
    name: str
    t: np.ndarray                      # Time in seconds, starting at 0
    signals: Dict[str, np.ndarray]
    fault_time: Optional[float]        # Set to seconds on the same clock as t, or None
    fault_type: str


def inspect_csv(path: str, n_rows: int = 5) -> None:
    # Print the columns and first rows of a CSV, to fix LoaderConfig 
    df = pd.read_csv(path)
    print(f"{path}: {len(df)} rows")
    print("columns:", list(df.columns))
    print(df.head(n_rows).to_string())


def infer_fault_type(name: str) -> str:
    # Guess the fault type from the sequence folder name 
    lowered = name.lower()
    if "no_failure" in lowered or "no-failure" in lowered:
        return "none"
    match = re.search(r"([a-z_]+)_failure", lowered)
    return match.group(1).strip("_") if match else "unknown"


def _find_one(folder: Path, pattern: str) -> Path:
    matches = sorted(folder.glob(pattern))
    if not matches:
        raise FileNotFoundError(f"No file matching {pattern!r} in {folder}")
    return matches[0]


def _seconds(raw_time: np.ndarray, in_ns: bool) -> np.ndarray:
    return raw_time.astype(float) / (1e9 if in_ns else 1.0)


def load_flight(folder: str | Path, cfg: Optional[LoaderConfig] = None) -> Flight:
    cfg = cfg or LoaderConfig()
    folder = Path(folder)

    roll = pd.read_csv(_find_one(folder, cfg.roll_glob))
    pitch = pd.read_csv(_find_one(folder, cfg.pitch_glob))

    t_abs = _seconds(roll[cfg.time_col].to_numpy(), cfg.time_in_ns)
    t0 = t_abs[0]
    t = t_abs - t0

    # Re-sample pitch onto the roll time base (both topics are published at the same rate).
    t_pitch = _seconds(pitch[cfg.time_col].to_numpy(), cfg.time_in_ns) - t0
    roll_cmd = roll[cfg.cmd_col].to_numpy(dtype=float)
    roll_meas = roll[cfg.meas_col].to_numpy(dtype=float)
    pitch_cmd = np.interp(t, t_pitch, pitch[cfg.cmd_col].to_numpy(dtype=float))
    pitch_meas = np.interp(t, t_pitch, pitch[cfg.meas_col].to_numpy(dtype=float))

    signals = {
        "roll_cmd": roll_cmd,
        "roll_meas": roll_meas,
        "roll_err": roll_meas - roll_cmd,       # y_roll - u_roll (from Paper)
        "pitch_cmd": pitch_cmd,
        "pitch_meas": pitch_meas,
        "pitch_err": pitch_meas - pitch_cmd,
    }

    onsets = []
    for path in sorted(folder.glob(cfg.failure_glob)):
        df = pd.read_csv(path)
        active = df[cfg.failure_col].astype(float).to_numpy() > 0
        if active.any():
            first = _seconds(df[cfg.time_col].to_numpy(), cfg.time_in_ns)[int(np.argmax(active))]
            onsets.append(first - t0)
    fault_time = min(onsets) if onsets else None

    return Flight(folder.name, t, signals, fault_time, infer_fault_type(folder.name))


def iter_flights(data_dir: str | Path, cfg: Optional[LoaderConfig] = None) -> Iterator[Flight]:
    # Yields every sub-folder of data_dir that contains a roll file
    cfg = cfg or LoaderConfig()
    for folder in sorted(Path(data_dir).iterdir()):
        if folder.is_dir() and any(folder.glob(cfg.roll_glob)):
            yield load_flight(folder, cfg)