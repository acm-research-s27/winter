"""SHRINCS key generation, signing and verification.

Secret key (82 bytes): sk_seed | sk_prf | pk_seed | sl_root | shape, depth | sf_root
Public key (48 bytes): pk_seed | sl_root | sf_root

`sign` takes the state counter as an argument and does nothing to protect it.
Passing the same counter twice with different messages reuses a one-time key.
Keeping the counter safe is the wallet's job (see `wallet/`).
"""

from dataclasses import dataclass
from typing import Optional

from . import params as P
from .fxmss import fxmss_root, fxmss_root_from_sig, fxmss_sign, leaf_select
from .hashes import Hasher, h_msg_sf, prf_msg_sf
from .stateless import slh_sign, slh_verify, xmss_root

UNBALANCED = P.FXMSS_SHAPE_UNBALANCED
BALANCED = P.FXMSS_SHAPE_BALANCED


class ContextTooLong(ValueError):
    """The context is longer than 255 bytes."""


class InvalidFxmssStructure(ValueError):
    """Unknown tree shape, depth of zero, or a balanced depth above 32."""


def _check_structure(shape: int, depth: int) -> None:
    if shape not in (UNBALANCED, BALANCED) or depth == 0:
        raise InvalidFxmssStructure()
    if shape == BALANCED and depth > P.BXMSS_MAX_DEPTH:
        raise InvalidFxmssStructure()


def keygen(seed: bytes, sf_structure: bytes) -> tuple[bytes, bytes]:
    """Return (secret_key, public_key) from a 48-byte seed and a 2-byte tree
    structure (shape byte, depth byte)."""
    if len(seed) != 48 or len(sf_structure) != 2:
        raise ValueError("seed must be 48 bytes and sf_structure 2 bytes")
    shape, depth = sf_structure
    _check_structure(shape, depth)
    sk_seed, sk_prf, pk_seed = seed[:16], seed[16:32], seed[32:]
    sl_root = xmss_root(sk_seed, pk_seed, P.SPHX_LAYER_COUNT - 1, 0)
    sf_root = fxmss_root(sk_seed, pk_seed, shape, depth)
    return seed + sl_root + bytes(sf_structure) + sf_root, pk_seed + sl_root + sf_root


def pubkey_from_seckey(sk: bytes) -> bytes:
    return sk[32:64] + sk[66:82]


def _bound_message(ctx: bytes, sl_root: bytes, message: bytes) -> bytes:
    return bytes([0, len(ctx)]) + ctx + sl_root + message


def sign(message: bytes, ctx: bytes, sk: bytes, state_ctr: Optional[int],
         opt_rand: Optional[bytes] = None) -> bytes:
    """Sign on the stateful path if `state_ctr` names an unused-looking key,
    otherwise (None, or tree used up) on the stateless path."""
    if len(ctx) > 255:
        raise ContextTooLong()
    if len(sk) != 82:
        raise ValueError("secret key must be 82 bytes")
    if state_ctr is not None and state_ctr < 0:
        raise ValueError("state_ctr cannot be negative")
    sk_seed, sk_prf, pk_seed, sl_root = sk[:16], sk[16:32], sk[32:48], sk[48:64]
    shape, depth = sk[64], sk[65]
    sf_root = sk[66:82]
    _check_structure(shape, depth)

    leaf = leaf_select(shape, depth, state_ctr)
    if leaf is None:
        return bytes([P.FXMSS_HEIGHT]) + slh_sign(sf_root + message, ctx, sk_seed, sk_prf, pk_seed, sl_root, opt_rand)

    leaf_index, leaf_height = leaf
    M = _bound_message(ctx, sl_root, message)
    R = prf_msg_sf(sk_prf, pk_seed, leaf_height, leaf_index, M)
    digest = h_msg_sf(R, pk_seed, sf_root, leaf_height, leaf_index, M)
    body = fxmss_sign(digest, sk_seed, pk_seed, leaf_index, leaf_height, shape, depth)
    return bytes([leaf_height]) + R + leaf_index.to_bytes(_index_size(leaf_height), "big") + body


def _index_size(leaf_height: int) -> int:
    return (min(P.FXMSS_HEIGHT - leaf_height, P.FXMSS_INDEX_BITS) + 7) // 8


@dataclass(frozen=True)
class StatefulSignature:
    """The parts of a stateful signature. (leaf_height, leaf_index) names the
    one-time key that made it; two signatures from one public key with the same
    pair mean that key was used twice."""
    leaf_height: int
    leaf_index: int
    R: bytes
    counter: int
    chain_nodes: tuple[bytes, ...]
    auth_path: tuple[bytes, ...]


def parse_stateful(signature: bytes) -> Optional[StatefulSignature]:
    """Split a stateful signature into its fields, or None if the bytes do not
    have the shape of one. Does not check validity."""
    if not P.SHRINCS_SF_SIGNATURE_SIZE_MIN <= len(signature) <= P.SHRINCS_SF_SIGNATURE_SIZE_MAX:
        return None
    leaf_height = signature[0]
    if leaf_height >= P.FXMSS_HEIGHT:
        return None
    depth = P.FXMSS_HEIGHT - leaf_height
    n = _index_size(leaf_height)
    leaf_index = int.from_bytes(signature[17: 17 + n], "big")
    if depth < P.FXMSS_INDEX_BITS and leaf_index >= 2**depth:
        return None
    body = signature[17 + n:]
    if len(body) != P.WOTS_C_SIG_SIZE + 16 * depth:
        return None
    nodes = tuple(body[2 + 16 * i: 18 + 16 * i] for i in range(P.WOTS_C_CHAIN_COUNT))
    path = tuple(body[i: i + 16] for i in range(P.WOTS_C_SIG_SIZE, len(body), 16))
    return StatefulSignature(leaf_height, leaf_index, signature[1:17],
                             int.from_bytes(body[:2], "big"), nodes, path)


def is_stateless(signature: bytes) -> bool:
    return len(signature) > 0 and signature[0] == P.FXMSS_HEIGHT


def verify(message: bytes, signature: bytes, ctx: bytes, pk: bytes) -> bool:
    if len(ctx) > 255 or len(pk) != 48 or len(signature) == 0:
        return False
    pk_seed, sl_root, sf_root = pk[:16], pk[16:32], pk[32:]

    if is_stateless(signature):
        return slh_verify(sf_root + message, signature[1:], ctx, pk_seed, sl_root)

    parts = parse_stateful(signature)
    if parts is None:
        return False
    M = _bound_message(ctx, sl_root, message)
    digest = h_msg_sf(parts.R, pk_seed, sf_root, parts.leaf_height, parts.leaf_index, M)
    body = signature[17 + _index_size(parts.leaf_height):]
    root = fxmss_root_from_sig(Hasher(pk_seed), body, digest, parts.leaf_index, parts.leaf_height)
    return root is not None and root == sf_root
