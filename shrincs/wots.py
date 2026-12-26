"""Winternitz one-time signatures.

WOTS+C is the one-time key of the stateful path. A message digest is mapped to
32 numbers in 0..15, one per hash chain, and the signer reveals each chain at
that position. There is no checksum: the signer instead searches for a counter
that makes the 32 numbers add up to exactly 240. Because the sum is fixed, an
attacker who sees one signature cannot move every chain forward and still have
a valid set. Seeing two signatures from the same key breaks that argument,
which is the reuse problem this project studies.

WOTS-TW is the checksum variant used inside the stateless path.
"""

from typing import Optional

from . import params as P
from .hashes import Hasher, adrs, base_2b


class WotsCGrindExhausted(ValueError):
    """No 16-bit counter produced the required sum. Not expected in practice."""


# WOTS+C (stateful path). A key is addressed by its FXMSS node (height, index).

def wots_c_indexes(hs: Hasher, digest: bytes, height: int, index: int, counter: int) -> Optional[list[int]]:
    """Chain positions for `digest` under `counter`, or None if the sum is wrong."""
    idx = base_2b(hs.h_grind(height, index, digest, counter), P.WOTS_C_CHAIN_BITS, P.WOTS_C_CHAIN_COUNT)
    return idx if sum(idx) == P.WOTS_C_CONSTANT_SUM else None


def wots_c_grind(hs: Hasher, digest: bytes, height: int, index: int) -> tuple[int, list[int]]:
    """Smallest counter that gives a valid set of chain positions."""
    for counter in range(2**16):
        idx = wots_c_indexes(hs, digest, height, index, counter)
        if idx is not None:
            return counter, idx
    raise WotsCGrindExhausted()


def _wots_c_secret(hs: Hasher, sk_seed: bytes, height: int, index: int,
                   shape: int, depth: int, chain: int) -> bytes:
    return hs.th(adrs(height, index, P.SF_WOTS_C_PRF, (shape << 24) + (depth << 16), chain), sk_seed)


def wots_c_pubkey(hs: Hasher, sk_seed: bytes, height: int, index: int, shape: int, depth: int) -> bytes:
    tips = b"".join(
        hs.chain(_wots_c_secret(hs, sk_seed, height, index, shape, depth, i),
                 0, P.WOTS_C_CHAIN_MAX, height, index, P.SF_WOTS_C_HASH, 0, i)
        for i in range(P.WOTS_C_CHAIN_COUNT)
    )
    return hs.th(adrs(height, index, P.SF_WOTS_C_PK), tips)


def wots_c_sign(hs: Hasher, digest: bytes, sk_seed: bytes, height: int, index: int,
                shape: int, depth: int) -> bytes:
    counter, idx = wots_c_grind(hs, digest, height, index)
    nodes = b"".join(
        hs.chain(_wots_c_secret(hs, sk_seed, height, index, shape, depth, i),
                 0, idx[i], height, index, P.SF_WOTS_C_HASH, 0, i)
        for i in range(P.WOTS_C_CHAIN_COUNT)
    )
    return counter.to_bytes(2, "big") + nodes


def wots_c_pubkey_from_sig(hs: Hasher, sig: bytes, digest: bytes, height: int, index: int) -> Optional[bytes]:
    idx = wots_c_indexes(hs, digest, height, index, int.from_bytes(sig[:2], "big"))
    if idx is None:
        return None
    tips = b"".join(
        hs.chain(sig[2 + 16 * i: 18 + 16 * i], idx[i], P.WOTS_C_CHAIN_MAX,
                 height, index, P.SF_WOTS_C_HASH, 0, i)
        for i in range(P.WOTS_C_CHAIN_COUNT)
    )
    return hs.th(adrs(height, index, P.SF_WOTS_C_PK), tips)


# WOTS-TW (stateless path). A key is addressed by (layer, tree, keypair).

def wots_tw_indexes(message: bytes) -> list[int]:
    idx = base_2b(message, P.WOTS_TW_CHAIN_BITS, P.WOTS_TW_CHAIN_COUNT1)
    checksum = P.WOTS_TW_CHECKSUM_MAX - sum(idx)
    shifts = range(P.WOTS_TW_CHAIN_BITS * (P.WOTS_TW_CHAIN_COUNT2 - 1), -1, -P.WOTS_TW_CHAIN_BITS)
    return idx + [(checksum >> s) & P.WOTS_TW_CHAIN_MAX for s in shifts]


def _wots_tw_secret(hs: Hasher, sk_seed: bytes, layer: int, tree: int, keypair: int, chain: int) -> bytes:
    return hs.th(adrs(layer, tree, P.SL_WOTS_TW_PRF, keypair, chain), sk_seed)


def wots_tw_pubkey(hs: Hasher, sk_seed: bytes, layer: int, tree: int, keypair: int) -> bytes:
    tips = b"".join(
        hs.chain(_wots_tw_secret(hs, sk_seed, layer, tree, keypair, i),
                 0, P.WOTS_TW_CHAIN_MAX, layer, tree, P.SL_WOTS_TW_HASH, keypair, i)
        for i in range(P.WOTS_TW_CHAIN_COUNT)
    )
    return hs.th(adrs(layer, tree, P.SL_WOTS_TW_PK, keypair), tips)


def wots_tw_sign(hs: Hasher, message: bytes, sk_seed: bytes, layer: int, tree: int, keypair: int) -> bytes:
    idx = wots_tw_indexes(message)
    return b"".join(
        hs.chain(_wots_tw_secret(hs, sk_seed, layer, tree, keypair, i),
                 0, idx[i], layer, tree, P.SL_WOTS_TW_HASH, keypair, i)
        for i in range(P.WOTS_TW_CHAIN_COUNT)
    )


def wots_tw_pubkey_from_sig(hs: Hasher, sig: bytes, message: bytes, layer: int, tree: int, keypair: int) -> bytes:
    idx = wots_tw_indexes(message)
    tips = b"".join(
        hs.chain(sig[16 * i: 16 * i + 16], idx[i], P.WOTS_TW_CHAIN_MAX,
                 layer, tree, P.SL_WOTS_TW_HASH, keypair, i)
        for i in range(P.WOTS_TW_CHAIN_COUNT)
    )
    return hs.th(adrs(layer, tree, P.SL_WOTS_TW_PK, keypair), tips)
