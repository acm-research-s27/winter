"""A basic single-key SHRINCS wallet.

It holds one key and its saved count, and signs messages (stand-ins for
payments). When the count is healthy it uses the small stateful signature.
When the count is missing, unreadable or used up it falls back to the large
stateless signature, which needs no count.

Test use only: the secret key is stored unencrypted next to the count.
"""

from dataclasses import dataclass
from pathlib import Path

import shrincs
from shrincs.api import _check_structure
from shrincs.fxmss import leaf_count

from .state import CounterStore, StateUnavailable


@dataclass(frozen=True)
class Signed:
    signature: bytes
    path: str             # "stateful" or "stateless"
    counter: int | None   # which one-time key was used, if stateful
    reason: str           # why this path was chosen


class Wallet:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.secret_key = (self.folder / "secret.key").read_bytes()
        if len(self.secret_key) != 82:
            raise ValueError("secret key must be 82 bytes")
        _check_structure(self.secret_key[64], self.secret_key[65])   # before any count is taken
        self.public_key = shrincs.pubkey_from_seckey(self.secret_key)
        shape, depth = self.secret_key[64], self.secret_key[65]
        self.state = CounterStore(self.folder / "count.json", self.public_key, leaf_count(shape, depth))

    @classmethod
    def create(cls, folder: Path, seed: bytes, structure: bytes = bytes([shrincs.UNBALANCED, 8])) -> "Wallet":
        folder = Path(folder)
        secret_key, _ = shrincs.keygen(seed, structure)   # fails before anything is written
        folder.mkdir(parents=True, exist_ok=False)
        (folder / "secret.key").write_bytes(secret_key)
        wallet = cls(folder)
        wallet.state.create()
        return wallet

    def sign(self, message: bytes, ctx: bytes = b"") -> Signed:
        try:
            counter = self.state.take()   # saved to disk before any signing
        except StateUnavailable as why:
            sig = shrincs.sign(message, ctx, self.secret_key, None)
            return Signed(sig, "stateless", None, str(why))
        sig = shrincs.sign(message, ctx, self.secret_key, counter)
        return Signed(sig, "stateful", counter, "count healthy")

    def verify(self, message: bytes, signature: bytes, ctx: bytes = b"") -> bool:
        return shrincs.verify(message, signature, ctx, self.public_key)
