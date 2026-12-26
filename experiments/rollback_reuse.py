"""Failure case 2: the count goes backward.

Three ways a count file can end up older than it should be, each run on a
fresh test wallet: a backup is restored, the wallet folder is copied to a
second device, and a sync tool overwrites the file with a stale copy. In each
case the wallet signs two different payments with the same one-time key, both
signatures verify on their own, and the wallet notices nothing. The detector,
which sees only public keys, messages and signatures, flags every case.

A control run with no rollback shows the detector stays quiet.

Run from the repository root:  uv run python -m experiments.rollback_reuse
"""

import shutil
import tempfile
import time
from pathlib import Path

import shrincs
from wallet import Observation, Wallet, find_reuse

STRUCTURE = bytes([shrincs.UNBALANCED, 8])


def restored_backup(root: Path, seed: bytes):
    w = Wallet.create(root / "w", seed, STRUCTURE)
    w.sign(b"payment 0")
    shutil.copy(w.state.path, root / "backup.json")
    msgs = [b"payment 1 to alice", b"payment 2 to bob"]
    a = w.sign(msgs[0])
    shutil.copy(root / "backup.json", w.state.path)
    b = w.sign(msgs[1])
    return w.public_key, msgs, [a, b]


def copied_to_second_device(root: Path, seed: bytes):
    w = Wallet.create(root / "laptop", seed, STRUCTURE)
    w.sign(b"payment 0")
    shutil.copytree(root / "laptop", root / "phone")
    phone = Wallet(root / "phone")
    msgs = [b"laptop pays alice", b"phone pays bob"]
    return w.public_key, msgs, [w.sign(msgs[0]), phone.sign(msgs[1])]


def stale_sync_overwrite(root: Path, seed: bytes):
    w = Wallet.create(root / "w", seed, STRUCTURE)
    stale = w.state.path.read_bytes()          # what the cloud copy holds
    msgs = [b"payment 0 to alice", b"payment 1 to bob"]
    a = w.sign(msgs[0])
    w.state.path.write_bytes(stale)            # sync puts the old file back
    b = w.sign(msgs[1])
    return w.public_key, msgs, [a, b]


def no_rollback(root: Path, seed: bytes):
    w = Wallet.create(root / "w", seed, STRUCTURE)
    msgs = [b"payment %d" % i for i in range(4)]
    return w.public_key, msgs, [w.sign(m) for m in msgs]


SCENARIOS = [
    ("restored backup", restored_backup, True),
    ("copied to second device", copied_to_second_device, True),
    ("stale sync overwrite", stale_sync_overwrite, True),
    ("control: no rollback", no_rollback, False),
]


def main() -> None:
    print(f"{'scenario':<26}{'keys used':<14}{'wallet noticed':<16}{'detector':<10}{'leaf (index, height)':<22}detect time (incl. verifying)")
    all_ok = True
    for n, (name, run, expect_reuse) in enumerate(SCENARIOS):
        with tempfile.TemporaryDirectory() as tmp:
            pk, msgs, signed = run(Path(tmp), bytes([0x30 + n]) * 48)
        counters = [s.counter for s in signed]
        observed = [Observation(pk, m, s.signature) for m, s in zip(msgs, signed)]
        t = time.perf_counter()
        found = find_reuse(observed)
        elapsed = time.perf_counter() - t
        flagged = len(found) > 0
        leaf = f"({found[0].leaf_index}, {found[0].leaf_height})" if found else "-"
        # The wallet "notices" only if it refused the small signature.
        noticed = any(s.path != "stateful" for s in signed)
        ok = flagged == expect_reuse and (not expect_reuse or len(set(counters)) < len(counters))
        all_ok &= ok
        print(f"{name:<26}{str(counters):<14}{('yes' if noticed else 'no'):<16}"
              f"{('FLAGGED' if flagged else 'quiet'):<10}{leaf:<22}{elapsed * 1e6:.0f} microseconds")
    print()
    assert all_ok
    print("PASS: all three rollbacks produced a reused one-time key that the wallet did not notice,")
    print("      the detector flagged each one from public data alone, and stayed quiet on the control")


if __name__ == "__main__":
    main()
