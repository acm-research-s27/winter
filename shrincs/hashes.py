"""Hash layer: addresses, tweakable hashes, PRFs and message digests.

Every tweakable hash in SHRINCS is SHA-256 over `pk_seed`, 48 zero bytes, a
22-byte address and a payload, truncated to 16 bytes. The first 64 bytes are
exactly one SHA-256 block and never change for a given key, so `Hasher` absorbs
them once and copies that state for each call.
"""

import hashlib
import hmac
import struct

from . import params as P

_ADRS = struct.Struct(">BQBIII")  # height, index, type, word1, word2, word3


def adrs(height: int, index: int, kind: int, w1: int = 0, w2: int = 0, w3: int = 0) -> bytes:
    """Serialize a 22-byte address."""
    return _ADRS.pack(height, index, kind, w1, w2, w3)


def base_2b(x: bytes, b: int, out_len: int) -> list[int]:
    """Split the leading `out_len * b` bits of `x` into `out_len` integers of
    `b` bits each. Bits past the end of `x` read as zero."""
    need = out_len * b
    nbytes = (need + 7) // 8
    value = int.from_bytes(x[:nbytes].ljust(nbytes, b"\x00"), "big") >> (nbytes * 8 - need)
    mask = (1 << b) - 1
    return [(value >> (b * (out_len - 1 - i))) & mask for i in range(out_len)]


class Hasher:
    """Tweakable hashes bound to one public seed."""

    def __init__(self, pk_seed: bytes):
        if len(pk_seed) != P.N:
            raise ValueError("pk_seed must be 16 bytes")
        self.pk_seed = pk_seed
        self._mid = hashlib.sha256(pk_seed + bytes(48))

    def th(self, address: bytes, payload: bytes) -> bytes:
        """F, H, T_sl, T_sf, T_k and PRF all have this one shape."""
        h = self._mid.copy()
        h.update(address)
        h.update(payload)
        return h.digest()[: P.N]

    def chain(self, node: bytes, start: int, stop: int,
              height: int, index: int, kind: int, w1: int, chain_index: int) -> bytes:
        """Walk a Winternitz chain from position `start` to `stop`."""
        mid, pack = self._mid, _ADRS.pack
        for j in range(start, stop):
            h = mid.copy()
            h.update(pack(height, index, kind, w1, chain_index, j))
            h.update(node)
            node = h.digest()[:16]
        return node

    def h_grind(self, height: int, index: int, digest: bytes, counter: int) -> bytes:
        """WOTS+C grinding hash. Only the first 10 address bytes are used."""
        h = self._mid.copy()
        h.update(adrs(height, index, P.SF_WOTS_C_GRIND)[:10])
        h.update(digest)
        h.update(bytes(8))
        h.update(counter.to_bytes(2, "big"))
        return h.digest()[: P.N]


def _leaf_tag(leaf_height: int, leaf_index: int) -> bytes:
    return bytes([leaf_height]) + leaf_index.to_bytes(8, "big")


def h_msg_sl(R: bytes, pk_seed: bytes, sl_root: bytes, M: bytes) -> bytes:
    inner = hashlib.sha256(R + pk_seed + sl_root + M).digest()
    return hashlib.sha256(R + pk_seed + inner + bytes(4)).digest()


def h_msg_sf(R: bytes, pk_seed: bytes, sf_root: bytes,
             leaf_height: int, leaf_index: int, M: bytes) -> bytes:
    leaf = _leaf_tag(leaf_height, leaf_index)
    inner = hashlib.sha256(R + pk_seed + sf_root + leaf + M).digest()
    return hashlib.sha256(R + pk_seed + inner + leaf).digest()


def prf_msg_sl(sk_prf: bytes, opt_rand: bytes, M: bytes) -> bytes:
    return hmac.new(sk_prf, opt_rand + M, hashlib.sha256).digest()[: P.N]


def prf_msg_sf(sk_prf: bytes, pk_seed: bytes, leaf_height: int, leaf_index: int, M: bytes) -> bytes:
    key = sk_prf + b"\xff" * 48
    return hmac.new(key, pk_seed + _leaf_tag(leaf_height, leaf_index) + M, hashlib.sha256).digest()[: P.N]
