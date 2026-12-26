"""Official test vectors.

The specification repository does not publish the vector files themselves, only
a SHA-256 fingerprint of each (`reference/vectors/*.csv.fp`). The inputs below
are the ones listed in `reference/tools/gen_test_vectors.py`. We rebuild each
CSV file using only our own implementation and require its SHA-256 to equal the
published fingerprint. A single wrong byte in any key or signature would change
the hash.
"""

import csv
import hashlib
import io
from pathlib import Path

import pytest

import shrincs

VECTORS = Path(__file__).resolve().parent.parent / "reference" / "vectors"

KEYGEN_INPUTS = [  # (seed label, balanced, depth)
    (b"bxmss-5", True, 5),
    (b"bxmss-8", True, 8),
    (b"uxmss-5", False, 5),
    (b"uxmss-6", False, 6),
    (b"uxmss-8", False, 8),
    (b"uxmss-255", False, 255),
]

SK_U6 = bytes.fromhex(
    "9808b8a20a3985fe718939c9346d8965" "d46620508f040f53774de8070795a061"
    "759a6b5e090187b5ec68cd47e03b7339" "b001fdf281e15e0cdf8f43c54ebc8a96"
    "0006" "08aaad9493ab2c607c3c3addfa746b6b")
SK_B5 = bytes.fromhex(
    "659f1db58b8e2d879fc3915ba778c93b" "62262cbc144bf4707d0705780ba2e2e8"
    "fd88bc133af444b91aa77bcd01bd27dd" "a8750154f486a3e00a563d51d96729ad"
    "0105" "d5dab9e1d2e67006791e40f0a8e5f1a9")
SK_U255 = bytes.fromhex(
    "da5224d25101b32ec768fe5d206ec439" "c1fd6eedad5b4f07ead77a8a36b1158b"
    "18c9d2e2458f0582e6c6b00c8730d32e" "4f1e1570c8dba6513f40863fb1182bd0"
    "00ff" "3f9abe47a311611b9c19528571e21f23")

SIGNATURE_INPUTS = [  # (secret key, state counter); message b"hello", empty context
    (SK_U6, 0), (SK_U6, 2), (SK_B5, 22), (SK_U6, None), (SK_U255, 64), (SK_U255, 254),
]


def _csv_sha256(header: list[str], rows: list[list]) -> str:
    buf = io.StringIO(newline="")
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows(rows)
    return hashlib.sha256(buf.getvalue().encode("utf-8")).hexdigest()


def _published(name: str) -> str:
    return (VECTORS / f"{name}.csv.fp").read_text().strip()


def test_keygen_vectors_reproduce_published_fingerprint():
    rows = []
    for label, balanced, depth in KEYGEN_INPUTS:
        structure = bytes([shrincs.BALANCED if balanced else shrincs.UNBALANCED, depth])
        seed = (hashlib.sha256(label + b"1").digest() + hashlib.sha256(label + b"2").digest())[:48]
        sk, pk = shrincs.keygen(seed, structure)
        rows.append([seed.hex(), structure.hex(), sk.hex(), pk.hex()])
    assert _csv_sha256(["seed", "structure", "seckey", "pubkey"], rows) == _published("keygen")


@pytest.mark.slow
def test_signature_vectors_reproduce_published_fingerprint():
    rows = []
    for sk, ctr in SIGNATURE_INPUTS:
        pk = shrincs.pubkey_from_seckey(sk)
        sig = shrincs.sign(b"hello", b"", sk, ctr)
        assert shrincs.verify(b"hello", sig, b"", pk)
        rows.append([sk.hex(), pk.hex(), b"hello".hex(), "", "", "" if ctr is None else ctr, sig.hex()])
    header = ["seckey", "pubkey", "message", "ctx", "opt_rand", "state_ctr", "signature"]
    assert _csv_sha256(header, rows) == _published("signatures_valid")
