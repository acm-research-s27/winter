"""Smallest end-to-end demonstration: make a key, sign with both paths, verify.

Run from the repository root:  uv run python -m experiments.demo
"""

import time

import shrincs

SEED = bytes.fromhex("c3" * 48)  # fixed test seed


def timed(fn, *args):
    t = time.perf_counter()
    out = fn(*args)
    return out, time.perf_counter() - t


def main() -> None:
    (keys, t_keygen) = timed(shrincs.keygen, SEED, bytes([shrincs.UNBALANCED, 8]))
    secret_key, public_key = keys
    print(f"keygen               {t_keygen:6.2f} s   secret key {len(secret_key)} bytes, public key {len(public_key)} bytes")

    message = b"pay 5 test coins to alice"
    small, t_small = timed(shrincs.sign, message, b"", secret_key, 0)
    ok_small, t_vs = timed(shrincs.verify, message, small, b"", public_key)
    print(f"stateful sign        {t_small:6.2f} s   {len(small)} bytes   verify {ok_small} in {t_vs * 1000:.1f} ms")

    big, t_big = timed(shrincs.sign, message, b"", secret_key, None)
    ok_big, t_vb = timed(shrincs.verify, message, big, b"", public_key)
    print(f"stateless sign       {t_big:6.2f} s   {len(big)} bytes  verify {ok_big} in {t_vb * 1000:.1f} ms")

    wrong = shrincs.verify(b"pay 500 test coins to mallory", small, b"", public_key)
    print(f"changed message verifies: {wrong}")
    assert ok_small and ok_big and not wrong
    print(f"PASS: both paths verify; stateless is {len(big) / len(small):.2f}x the size of the first stateful signature")


if __name__ == "__main__":
    main()
