"""Our implementation of SHRINCS (draft BIP 363, specification version 0.2.0).

Written from the specification and checked byte for byte against the authors'
reference in `reference/`. Research code: not constant-time, not audited.
"""

from .api import (
    BALANCED,
    UNBALANCED,
    ContextTooLong,
    InvalidFxmssStructure,
    StatefulSignature,
    is_stateless,
    keygen,
    parse_stateful,
    pubkey_from_seckey,
    sign,
    verify,
)
from .wots import WotsCGrindExhausted

__all__ = [
    "BALANCED", "UNBALANCED", "ContextTooLong", "InvalidFxmssStructure",
    "StatefulSignature", "WotsCGrindExhausted", "is_stateless", "keygen",
    "parse_stateful", "pubkey_from_seckey", "sign", "verify",
]
