"""End-to-end tests of keygen, sign and verify: byte-identical to the reference,
and rejecting everything that is not a valid signature."""

import pytest
from conftest import rand_bytes

import shrincs
from shrincs import params as P

STRUCTURES = [bytes([0, 1]), bytes([0, 4]), bytes([0, 9]), bytes([1, 1]), bytes([1, 4])]


@pytest.fixture(scope="module")
def keys():
    """One keypair per tree structure, from fixed seeds."""
    out = {}
    for n, s in enumerate(STRUCTURES):
        seed = bytes((n * 37 + i) % 256 for i in range(48))
        out[s] = shrincs.keygen(seed, s) + (seed,)
    return out


@pytest.mark.parametrize("structure", STRUCTURES)
def test_keygen_matches_reference(ref, keys, structure):
    sk, pk, seed = keys[structure]
    assert (sk, pk) == ref.shrincs_keygen(seed, structure)
    assert shrincs.pubkey_from_seckey(sk) == pk == ref.shrincs_pubkey_from_seckey(sk)
    assert len(sk) == 82 and len(pk) == 48


@pytest.mark.parametrize("structure", STRUCTURES)
def test_stateful_signatures_match_reference_for_every_leaf(ref, keys, rng, structure):
    sk, pk, _ = keys[structure]
    shape, depth = structure
    leaves = depth + 1 if shape == shrincs.UNBALANCED else 2**depth
    for ctr in range(leaves):
        msg, ctx = rand_bytes(rng, rng.randint(0, 80)), rand_bytes(rng, rng.randint(0, 20))
        sig = shrincs.sign(msg, ctx, sk, ctr)
        assert sig == ref.shrincs_sign(msg, ctx, sk, ctr, None)
        assert shrincs.verify(msg, sig, ctx, pk)
        assert ref.shrincs_verify(msg, sig, ctx, pk)
        assert P.SHRINCS_SF_SIGNATURE_SIZE_MIN <= len(sig) <= P.SHRINCS_SF_SIGNATURE_SIZE_MAX
        if shape == shrincs.UNBALANCED:
            d = min(ctr + 1, depth)  # how deep this one-time key sits
            # indicator + R + leaf index (1 byte per 8 levels) + WOTS+C + path
            assert len(sig) == 1 + 16 + (d + 7) // 8 + 514 + 16 * d


def test_deepest_unbalanced_tree_matches_reference(ref):
    seed = bytes(range(48))
    sk, pk = shrincs.keygen(seed, bytes([0, 255]))
    assert (sk, pk) == ref.shrincs_keygen(seed, bytes([0, 255]))
    for ctr in (0, 1, 31, 32, 33, 64, 254, 255):
        sig = shrincs.sign(b"deep", b"", sk, ctr)
        assert sig == ref.shrincs_sign(b"deep", b"", sk, ctr, None)
        assert shrincs.verify(b"deep", sig, b"", pk)
    assert len(shrincs.sign(b"deep", b"", sk, 255)) == P.SHRINCS_SF_SIGNATURE_SIZE_MAX


@pytest.mark.slow
def test_stateless_signature_matches_reference(ref, keys):
    sk, pk, _ = keys[bytes([0, 4])]
    for opt_rand in (None, bytes(range(16))):
        sig = shrincs.sign(b"fallback", b"ctx", sk, None, opt_rand)
        assert sig == ref.shrincs_sign(b"fallback", b"ctx", sk, None, opt_rand)
        assert len(sig) == P.SHRINCS_SL_SIGNATURE_SIZE == 5777
        assert shrincs.verify(b"fallback", sig, b"ctx", pk)
        assert ref.shrincs_verify(b"fallback", sig, b"ctx", pk)


def test_counter_past_the_last_leaf_falls_back_to_stateless(keys):
    sk, pk, _ = keys[bytes([0, 1])]
    sig = shrincs.sign(b"m", b"", sk, 2)  # depth 1 has leaves 0 and 1 only
    assert shrincs.is_stateless(sig) and len(sig) == 5777
    assert shrincs.verify(b"m", sig, b"", pk)


def test_stateless_signature_rejects_tampering(keys, rng):
    sk, pk, _ = keys[bytes([0, 1])]
    sig = shrincs.sign(b"m", b"", sk, None)
    assert not shrincs.verify(b"n", sig, b"", pk)
    assert not shrincs.verify(b"m", sig, b"x", pk)
    assert not shrincs.verify(b"m", sig[:-1], b"", pk)
    for _ in range(40):
        pos = rng.randrange(1, len(sig))
        bad = bytearray(sig)
        bad[pos] ^= 1 << rng.randrange(8)
        assert not shrincs.verify(b"m", bytes(bad), b"", pk)


@pytest.mark.parametrize("structure", STRUCTURES)
def test_stateful_signature_rejects_tampering(ref, keys, rng, structure):
    sk, pk, _ = keys[structure]
    sig = shrincs.sign(b"pay alice 5", b"ctx", sk, 0)
    assert shrincs.verify(b"pay alice 5", sig, b"ctx", pk)
    assert not shrincs.verify(b"pay alice 6", sig, b"ctx", pk)
    assert not shrincs.verify(b"pay alice 5", sig, b"other", pk)
    assert not shrincs.verify(b"pay alice 5", sig, b"ctx", pk[:-1] + bytes([pk[-1] ^ 1]))
    assert not shrincs.verify(b"pay alice 5", sig, b"ctx", pk[:47])
    assert not shrincs.verify(b"pay alice 5", sig[:-1], b"ctx", pk)
    assert not shrincs.verify(b"pay alice 5", sig + b"\x00", b"ctx", pk)
    assert not shrincs.verify(b"pay alice 5", b"", b"ctx", pk)
    for _ in range(150):
        pos = rng.randrange(len(sig))
        bad = bytearray(sig)
        bad[pos] ^= 1 << rng.randrange(8)
        bad = bytes(bad)
        ours = shrincs.verify(b"pay alice 5", bad, b"ctx", pk)
        assert ours == ref.shrincs_verify(b"pay alice 5", bad, b"ctx", pk)
        assert not ours


def test_signature_under_one_key_fails_under_another(keys):
    sk_a, _, _ = keys[bytes([0, 4])]
    _, pk_b, _ = keys[bytes([0, 9])]
    assert not shrincs.verify(b"m", shrincs.sign(b"m", b"", sk_a, 0), b"", pk_b)


def test_invalid_inputs_are_refused(ref, keys):
    seed = bytes(48)
    for bad in (bytes([2, 5]), bytes([0, 0]), bytes([1, 0]), bytes([1, 33])):
        with pytest.raises(shrincs.InvalidFxmssStructure):
            shrincs.keygen(seed, bad)
        assert isinstance(ref.shrincs_keygen(seed, bad), ref.Err)
    sk, pk, _ = keys[bytes([0, 1])]
    with pytest.raises(shrincs.ContextTooLong):
        shrincs.sign(b"m", bytes(256), sk, 0)
    assert not shrincs.verify(b"m", shrincs.sign(b"m", b"", sk, 0), bytes(256), pk)


def test_malformed_signer_inputs_are_refused(keys):
    sk, _, _ = keys[bytes([0, 4])]
    for bad_ctr in (-1, -5):
        with pytest.raises(ValueError):
            shrincs.sign(b"m", b"", sk, bad_ctr)
    for bad_sk in (sk[:40], sk[:81], sk + b"\x00"):
        with pytest.raises(ValueError):
            shrincs.sign(b"m", b"", bad_sk, 0)


def test_parse_stateful_names_the_one_time_key(keys):
    sk, _, _ = keys[bytes([0, 4])]
    for ctr in range(5):
        parts = shrincs.parse_stateful(shrincs.sign(b"m%d" % ctr, b"", sk, ctr))
        expected = (0, 251) if ctr == 4 else (1, 254 - ctr)
        assert (parts.leaf_index, parts.leaf_height) == expected
        assert len(parts.chain_nodes) == 32 and len(parts.auth_path) == 255 - parts.leaf_height
    assert shrincs.parse_stateful(shrincs.sign(b"m", b"", sk, None)) is None


def test_same_counter_same_message_is_deterministic(keys):
    sk, _, _ = keys[bytes([1, 4])]
    assert shrincs.sign(b"m", b"", sk, 3) == shrincs.sign(b"m", b"", sk, 3)
