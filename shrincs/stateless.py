"""The stateless path: SLH-DSA (SPHINCS+) with SHRINCS's parameter set.

A message picks, pseudorandomly, one of 2**45 few-time FORS keys. That FORS key
signs the message, and a chain of five XMSS trees (the hypertree) certifies the
FORS key up to the public root. No counter is needed, which is why this path is
the fallback when state is lost; the cost is a 5,777-byte signature.
"""

from functools import lru_cache
from typing import Optional

from . import params as P
from .hashes import Hasher, adrs, base_2b, h_msg_sl, prf_msg_sl
from .merkle import auth_path, build_levels, root_from_path
from .wots import wots_tw_pubkey, wots_tw_pubkey_from_sig, wots_tw_sign


# XMSS: one layer of the hypertree, 2**9 WOTS-TW keys under one root.

def _xmss_parent(hs: Hasher, layer: int, tree: int, lvl: int, i: int, pair: bytes) -> bytes:
    return hs.th(adrs(layer, tree, P.SL_XMSS_TREE, 0, lvl, i), pair)


@lru_cache(maxsize=8)
def _xmss_levels(sk_seed: bytes, pk_seed: bytes, layer: int, tree: int) -> list[list[bytes]]:
    hs = Hasher(pk_seed)
    leaves = [wots_tw_pubkey(hs, sk_seed, layer, tree, i) for i in range(2**P.SPHX_XMSS_HEIGHT)]
    return build_levels(leaves, lambda lvl, i, pair: _xmss_parent(hs, layer, tree, lvl, i, pair))


def xmss_root(sk_seed: bytes, pk_seed: bytes, layer: int, tree: int) -> bytes:
    return _xmss_levels(sk_seed, pk_seed, layer, tree)[-1][0]


def xmss_sign(hs: Hasher, message: bytes, sk_seed: bytes, keypair: int, layer: int, tree: int) -> bytes:
    levels = _xmss_levels(sk_seed, hs.pk_seed, layer, tree)
    return wots_tw_sign(hs, message, sk_seed, layer, tree, keypair) + b"".join(auth_path(levels, keypair))


def xmss_root_from_sig(hs: Hasher, keypair: int, sig: bytes, message: bytes, layer: int, tree: int) -> bytes:
    node = wots_tw_pubkey_from_sig(hs, sig[: P.WOTS_TW_CHAINS_SIZE], message, layer, tree, keypair)
    rest = sig[P.WOTS_TW_CHAINS_SIZE:]
    path = [rest[i: i + 16] for i in range(0, len(rest), 16)]
    return root_from_path(node, keypair, path,
                          lambda lvl, i, pair: _xmss_parent(hs, layer, tree, lvl, i, pair))


# Hypertree: five XMSS layers, each signing the root of the one below.

def hypertree_sign(hs: Hasher, message: bytes, sk_seed: bytes, tree: int, leaf: int) -> bytes:
    out = []
    for layer in range(P.SPHX_LAYER_COUNT):
        sig = xmss_sign(hs, message, sk_seed, leaf, layer, tree)
        out.append(sig)
        message = xmss_root_from_sig(hs, leaf, sig, message, layer, tree)
        leaf = tree % 2**P.SPHX_XMSS_HEIGHT
        tree >>= P.SPHX_XMSS_HEIGHT
    return b"".join(out)


def hypertree_root(hs: Hasher, message: bytes, sig: bytes, tree: int, leaf: int) -> bytes:
    size = P.SPHX_XMSS_SIGNATURE_SIZE
    for layer in range(P.SPHX_LAYER_COUNT):
        message = xmss_root_from_sig(hs, leaf, sig[layer * size: (layer + 1) * size], message, layer, tree)
        leaf = tree % 2**P.SPHX_XMSS_HEIGHT
        tree >>= P.SPHX_XMSS_HEIGHT
    return message


# FORS: ten small trees; a signature reveals one secret leaf from each.
# Nodes are numbered across the whole forest, not within one tree.

def _fors_parent(hs: Hasher, tree: int, keypair: int, lvl: int, i: int, pair: bytes) -> bytes:
    return hs.th(adrs(0, tree, P.SL_FORS_TREE, keypair, lvl, i), pair)


def _fors_secret(hs: Hasher, sk_seed: bytes, tree: int, keypair: int, node: int) -> bytes:
    return hs.th(adrs(0, tree, P.SL_FORS_PRF, keypair, 0, node), sk_seed)


def fors_sign(hs: Hasher, digest: bytes, sk_seed: bytes, tree: int, keypair: int) -> bytes:
    width = 2**P.SPHX_FORS_HEIGHT
    picks = base_2b(digest, P.SPHX_FORS_HEIGHT, P.SPHX_FORS_COUNT)
    out = []
    for t, pick in enumerate(picks):
        base = t * width
        leaves = [hs.th(adrs(0, tree, P.SL_FORS_TREE, keypair, 0, base + j),
                        _fors_secret(hs, sk_seed, tree, keypair, base + j))
                  for j in range(width)]
        levels = build_levels(
            leaves, lambda lvl, i, pair, t=t: _fors_parent(hs, tree, keypair, lvl, (t << (P.SPHX_FORS_HEIGHT - lvl)) + i, pair))
        out.append(_fors_secret(hs, sk_seed, tree, keypair, base + pick))
        out.extend(auth_path(levels, pick))
    return b"".join(out)


def fors_pubkey_from_sig(hs: Hasher, sig: bytes, digest: bytes, tree: int, keypair: int) -> bytes:
    picks = base_2b(digest, P.SPHX_FORS_HEIGHT, P.SPHX_FORS_COUNT)
    step = 16 * (P.SPHX_FORS_HEIGHT + 1)
    roots = []
    for t, pick in enumerate(picks):
        part = sig[t * step: (t + 1) * step]
        node_index = (t << P.SPHX_FORS_HEIGHT) + pick
        node = hs.th(adrs(0, tree, P.SL_FORS_TREE, keypair, 0, node_index), part[:16])
        path = [part[i: i + 16] for i in range(16, step, 16)]
        roots.append(root_from_path(node, node_index, path,
                                    lambda lvl, i, pair: _fors_parent(hs, tree, keypair, lvl, i, pair)))
    return hs.th(adrs(0, tree, P.SL_FORS_ROOTS, keypair), b"".join(roots))


# SLH-DSA sign and verify.

def _digest_fields(R: bytes, pk_seed: bytes, sl_root: bytes, M: bytes) -> tuple[bytes, int, int]:
    d = h_msg_sl(R, pk_seed, sl_root, M)
    a = P.FORS_DIGEST_SIZE
    b = a + P.SPHX_DIGEST_TREE_INDEX_SIZE
    tree = int.from_bytes(d[a:b], "big") % 2**P.SPHX_TREE_INDEX_BITS
    leaf = int.from_bytes(d[b: P.SPHX_DIGEST_PREFIX_SIZE], "big") % 2**P.SPHX_XMSS_HEIGHT
    return d[:a], tree, leaf


def _with_context(message: bytes, ctx: bytes) -> bytes:
    return bytes([0, len(ctx)]) + ctx + message


def slh_sign(message: bytes, ctx: bytes, sk_seed: bytes, sk_prf: bytes, pk_seed: bytes,
             sl_root: bytes, opt_rand: Optional[bytes]) -> bytes:
    hs = Hasher(pk_seed)
    M = _with_context(message, ctx)
    R = prf_msg_sl(sk_prf, pk_seed if opt_rand is None else opt_rand, M)
    fors_digest, tree, leaf = _digest_fields(R, pk_seed, sl_root, M)
    fors_sig = fors_sign(hs, fors_digest, sk_seed, tree, leaf)
    fors_pk = fors_pubkey_from_sig(hs, fors_sig, fors_digest, tree, leaf)
    return R + fors_sig + hypertree_sign(hs, fors_pk, sk_seed, tree, leaf)


def slh_verify(message: bytes, sig: bytes, ctx: bytes, pk_seed: bytes, sl_root: bytes) -> bool:
    if len(sig) != P.SPHX_SIGNATURE_SIZE:
        return False
    hs = Hasher(pk_seed)
    M = _with_context(message, ctx)
    R = sig[:16]
    fors_sig = sig[16: 16 + P.FORS_SIGNATURE_SIZE]
    fors_digest, tree, leaf = _digest_fields(R, pk_seed, sl_root, M)
    fors_pk = fors_pubkey_from_sig(hs, fors_sig, fors_digest, tree, leaf)
    return hypertree_root(hs, fors_pk, sig[16 + P.FORS_SIGNATURE_SIZE:], tree, leaf) == sl_root
