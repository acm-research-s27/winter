"""FXMSS: the stateful tree of WOTS+C one-time keys.

A node is named by (index, height). The root is (0, 255) and a node's depth is
255 minus its height. Two shapes are supported:

Unbalanced, depth d. A "spine" runs down the left edge. At each step down, the
right child is a one-time key, and the node at the very bottom of the spine is
one more, giving d + 1 keys. Counter c (for c < d) uses the key at depth c + 1,
so the first signature has the shortest path and each later one carries one
more 16-byte path node. The last counter, d, uses the bottom spine node, which
sits at depth d like the key before it, so those two signatures are the same
size. The leaf-index field also grows by one byte every 8 levels, up to 4.

Balanced, depth d. An ordinary complete binary tree with 2**d keys at the
bottom. Counter c uses key c; every signature is the same size.

The whole tree is rebuilt from the secret seed when needed and kept in a small
in-memory cache, since every signature needs sibling nodes from across it.
For that reason balanced trees deeper than 20 are refused here with
`TreeTooLarge`, although the specification allows depth up to 32.
"""

from functools import lru_cache
from typing import Optional

from . import params as P
from .hashes import Hasher, adrs
from .merkle import auth_path, build_levels, root_from_path
from .wots import wots_c_pubkey, wots_c_pubkey_from_sig, wots_c_sign

MAX_BALANCED_DEPTH_IN_MEMORY = 20


class TreeTooLarge(ValueError):
    """A balanced tree the specification allows but this implementation will
    not build in memory."""


def _parent(hs: Hasher, height: int, index: int, pair: bytes) -> bytes:
    return hs.th(adrs(height, index, P.SF_FXMSS_TREE), pair)


@lru_cache(maxsize=16)
def _unbalanced(sk_seed: bytes, pk_seed: bytes, depth: int) -> tuple[list[bytes], list[bytes]]:
    """Return (keys, spine). keys[k] is the one-time key hanging off the spine
    at depth k (k = 1..depth; keys[0] is unused). spine[k] is the spine node at
    depth k, so spine[0] is the root and spine[depth] is the bottom key."""
    hs = Hasher(pk_seed)
    shape = P.FXMSS_SHAPE_UNBALANCED
    keys = [b""] + [wots_c_pubkey(hs, sk_seed, P.FXMSS_HEIGHT - k, 1, shape, depth)
                    for k in range(1, depth + 1)]
    spine = [b""] * (depth + 1)
    spine[depth] = wots_c_pubkey(hs, sk_seed, P.FXMSS_HEIGHT - depth, 0, shape, depth)
    for k in range(depth - 1, -1, -1):
        spine[k] = _parent(hs, P.FXMSS_HEIGHT - k, 0, spine[k + 1] + keys[k + 1])
    return keys, spine


@lru_cache(maxsize=4)
def _balanced(sk_seed: bytes, pk_seed: bytes, depth: int) -> list[list[bytes]]:
    if depth > MAX_BALANCED_DEPTH_IN_MEMORY:
        raise TreeTooLarge(f"balanced depth {depth} is too large to build in memory")
    hs = Hasher(pk_seed)
    base = P.FXMSS_HEIGHT - depth
    leaves = [wots_c_pubkey(hs, sk_seed, base, i, P.FXMSS_SHAPE_BALANCED, depth)
              for i in range(2**depth)]
    return build_levels(leaves, lambda lvl, i, pair: _parent(hs, base + lvl, i, pair))


def fxmss_root(sk_seed: bytes, pk_seed: bytes, shape: int, depth: int) -> bytes:
    if shape == P.FXMSS_SHAPE_UNBALANCED:
        return _unbalanced(sk_seed, pk_seed, depth)[1][0]
    return _balanced(sk_seed, pk_seed, depth)[-1][0]


def leaf_count(shape: int, depth: int) -> int:
    """How many one-time keys the tree holds."""
    return depth + 1 if shape == P.FXMSS_SHAPE_UNBALANCED else 2**depth


def leaf_select(shape: int, depth: int, state_ctr: Optional[int]) -> Optional[tuple[int, int]]:
    """(leaf_index, leaf_height) for a counter value, or None if there is no
    counter or the tree is used up."""
    if state_ctr is None or state_ctr >= leaf_count(shape, depth):
        return None
    if shape == P.FXMSS_SHAPE_UNBALANCED:
        if state_ctr == depth:
            return 0, P.FXMSS_HEIGHT - depth
        return 1, P.FXMSS_HEIGHT - 1 - state_ctr
    return state_ctr, P.FXMSS_HEIGHT - depth


def fxmss_sign(digest: bytes, sk_seed: bytes, pk_seed: bytes,
               leaf_index: int, leaf_height: int, shape: int, depth: int) -> bytes:
    """WOTS+C signature followed by the path from that key to the root."""
    hs = Hasher(pk_seed)
    sig = wots_c_sign(hs, digest, sk_seed, leaf_height, leaf_index, shape, depth)
    if shape == P.FXMSS_SHAPE_UNBALANCED:
        keys, spine = _unbalanced(sk_seed, pk_seed, depth)
        d = P.FXMSS_HEIGHT - leaf_height
        first = spine[d] if leaf_index == 1 else keys[d]
        path = [first] + [keys[k] for k in range(d - 1, 0, -1)]
    else:
        path = auth_path(_balanced(sk_seed, pk_seed, depth), leaf_index)
    return sig + b"".join(path)


def fxmss_root_from_sig(hs: Hasher, sig: bytes, digest: bytes,
                        leaf_index: int, leaf_height: int) -> Optional[bytes]:
    """Recompute the root a signature commits to. The verifier does not need to
    know the tree's shape: the path alone says how to climb."""
    node = wots_c_pubkey_from_sig(hs, sig[: P.WOTS_C_SIG_SIZE], digest, leaf_height, leaf_index)
    if node is None:
        return None
    rest = sig[P.WOTS_C_SIG_SIZE:]
    path = [rest[i: i + 16] for i in range(0, len(rest), 16)]
    return root_from_path(node, leaf_index, path,
                          lambda lvl, i, pair: _parent(hs, leaf_height + lvl, i, pair))
