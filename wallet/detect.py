"""Reuse detector: the seed of the alarm.

Every stateful signature states, in the clear, which one-time key made it: the
leaf height (first byte) and leaf index. Two different valid signatures under
the same public key that name the same leaf mean that one-time key was used
twice. Nothing secret is needed to see this, which is why an outside observer
can catch what the network itself does not check.

Only signatures that verify are counted. Without that check, anyone could make
an honest key look reused by sending bytes that merely have the right shape.
"""

from collections import defaultdict
from dataclasses import dataclass

import shrincs


@dataclass(frozen=True)
class Observation:
    public_key: bytes
    message: bytes
    signature: bytes
    ctx: bytes = b""


@dataclass(frozen=True)
class Reuse:
    public_key: bytes
    leaf_height: int
    leaf_index: int
    signatures: tuple[bytes, ...]   # the distinct valid signatures sharing this leaf


def find_reuse(observed: list[Observation]) -> list[Reuse]:
    """Return one entry per one-time key that appears with two or more
    different valid signatures. Stateless signatures, invalid signatures and
    exact duplicates (the same payment seen twice) are ignored."""
    seen: dict[tuple[bytes, int, int], list[bytes]] = defaultdict(list)
    for ob in observed:
        parts = shrincs.parse_stateful(ob.signature)
        if parts is None:
            continue
        group = seen[(ob.public_key, parts.leaf_height, parts.leaf_index)]
        if ob.signature in group:
            continue
        if shrincs.verify(ob.message, ob.signature, ob.ctx, ob.public_key):
            group.append(ob.signature)
    return [Reuse(pk, h, i, tuple(sigs)) for (pk, h, i), sigs in seen.items() if len(sigs) > 1]
