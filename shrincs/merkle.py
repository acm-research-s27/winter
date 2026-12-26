"""Merkle tree helpers shared by FXMSS, XMSS and FORS."""

from collections.abc import Callable

ParentHash = Callable[[int, int, bytes], bytes]  # (level, index in level, left + right) -> node


def build_levels(leaves: list[bytes], parent: ParentHash) -> list[list[bytes]]:
    """Return every level of a complete binary tree, leaves first, root last.

    `parent(level, index, pair)` hashes the node at `level` (1 is just above
    the leaves) and position `index` within that level.
    """
    levels = [leaves]
    level = 0
    while len(levels[-1]) > 1:
        below = levels[-1]
        level += 1
        levels.append([parent(level, i, below[2 * i] + below[2 * i + 1])
                       for i in range(len(below) // 2)])
    return levels


def auth_path(levels: list[list[bytes]], leaf: int) -> list[bytes]:
    """Sibling of the leaf, then of each ancestor, up to just below the root."""
    return [levels[lvl][(leaf >> lvl) ^ 1] for lvl in range(len(levels) - 1)]


def root_from_path(node: bytes, leaf: int, path: list[bytes], parent: ParentHash) -> bytes:
    """Climb from a leaf to the root using an authentication path."""
    for lvl, sibling in enumerate(path):
        pos = leaf >> lvl
        pair = sibling + node if pos & 1 else node + sibling
        node = parent(lvl + 1, pos >> 1, pair)
    return node
