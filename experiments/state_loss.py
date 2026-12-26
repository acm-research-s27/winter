"""Failure case 1: the wallet loses its count.

Makes a wallet, signs a few payments normally, deletes the count file, and
signs again. The wallet must fall back to the stateless signature. Prints the
size of every signature so the cost of the fallback is visible.

Run from the repository root:  uv run python -m experiments.state_loss
"""

import tempfile
from pathlib import Path

import shrincs
from wallet import Wallet

SEED = bytes.fromhex("5a" * 48)  # fixed test seed, never used for real funds


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        w = Wallet.create(Path(tmp) / "wallet", SEED, bytes([shrincs.UNBALANCED, 8]))
        print("key: unbalanced tree, depth 8 (9 one-time keys)")
        print(f"{'payment':<10}{'path':<11}{'one-time key':<14}{'bytes':>6}{'vbytes':>8}  valid  note")

        rows = []
        for i in range(3):
            rows.append((i, w.sign(b"payment %d" % i)))
        w.state.path.unlink()                       # the count is lost here
        for i in range(3, 6):
            rows.append((i, w.sign(b"payment %d" % i)))

        for i, s in rows:
            ok = w.verify(b"payment %d" % i, s.signature)
            key = "-" if s.counter is None else str(s.counter)
            # Signatures are witness data, which Bitcoin counts at a quarter weight.
            print(f"{i:<10}{s.path:<11}{key:<14}{len(s.signature):>6}{len(s.signature) / 4:>8.1f}  {ok!s:<5}  {s.reason}")

        small = len(rows[0][1].signature)
        big = len(rows[3][1].signature)
        assert all(s.path == "stateful" for _, s in rows[:3])
        assert all(s.path == "stateless" for _, s in rows[3:])
        assert all(w.verify(b"payment %d" % i, s.signature) for i, s in rows)
        print()
        print(f"first stateful signature: {small} bytes; stateless fallback: {big} bytes")
        print(f"extra per payment after losing the count: {big - small} bytes ({big / small:.2f}x)")
        print("PASS: every payment after the loss used the stateless path, and every signature verified")


if __name__ == "__main__":
    main()
