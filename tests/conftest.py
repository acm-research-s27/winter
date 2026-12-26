"""Shared test setup. Makes our package and the authors' reference importable."""

import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = ROOT / "reference"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(REFERENCE))


@pytest.fixture(scope="session")
def ref():
    """The authors' reference implementation, used as the answer key."""
    from impl import shrincs as reference_impl
    return reference_impl


@pytest.fixture
def rng():
    return random.Random(0xB17C0)


def rand_bytes(rng: random.Random, n: int) -> bytes:
    return bytes(rng.getrandbits(8) for _ in range(n))
