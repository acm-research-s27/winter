"""Wallet behaviour: normal use, state loss, rollback, and detection."""

import shutil

import pytest

import shrincs
from wallet import Observation, StateUnavailable, Wallet, find_reuse

SEED = bytes(range(100, 148))


@pytest.fixture
def wallet(tmp_path):
    return Wallet.create(tmp_path / "w", SEED, bytes([shrincs.UNBALANCED, 3]))


def test_each_signature_uses_the_next_one_time_key(wallet):
    signed = [wallet.sign(b"payment %d" % i) for i in range(4)]
    assert [s.counter for s in signed] == [0, 1, 2, 3]
    assert all(s.path == "stateful" and wallet.verify(b"payment %d" % i, s.signature)
               for i, s in enumerate(signed))
    assert find_reuse([Observation(wallet.public_key, b"payment %d" % i, s.signature)
                       for i, s in enumerate(signed)]) == []


def test_used_up_tree_falls_back_to_stateless(wallet):
    for i in range(4):
        wallet.sign(b"p%d" % i)
    extra = wallet.sign(b"one more")
    assert extra.path == "stateless" and len(extra.signature) == 5777
    assert wallet.verify(b"one more", extra.signature)


def test_count_is_saved_before_signing(wallet, monkeypatch):
    """A crash inside signing must leave the count already moved on."""
    def crash(*args, **kwargs):
        raise RuntimeError("power cut")
    monkeypatch.setattr(shrincs, "sign", crash)
    with pytest.raises(RuntimeError):
        wallet.sign(b"never finished")
    assert wallet.state.peek() == 1


@pytest.mark.parametrize("damage", ["delete", "garbage", "wrong_key", "negative"])
def test_lost_or_damaged_count_falls_back_to_stateless(wallet, damage):
    wallet.sign(b"first")
    f = wallet.state.path
    if damage == "delete":
        f.unlink()
    elif damage == "garbage":
        f.write_text("{not json")
    elif damage == "wrong_key":
        f.write_text('{"pubkey": "00", "next": 1}')
    else:
        f.write_text('{"pubkey": "%s", "next": -1}' % wallet.public_key.hex())
    signed = wallet.sign(b"after damage")
    assert signed.path == "stateless" and signed.counter is None
    assert wallet.verify(b"after damage", signed.signature)


def test_second_signer_is_refused_while_lock_is_held(wallet):
    held = wallet.state._lock()
    try:
        with pytest.raises(StateUnavailable):
            wallet.state.take()
        assert wallet.sign(b"concurrent").path == "stateless"
    finally:
        import os
        os.close(held)
        os.unlink(wallet.state._lock_path())


def test_restored_backup_reuses_a_key_and_the_detector_sees_it(wallet, tmp_path):
    wallet.sign(b"payment 0")
    shutil.copy(wallet.state.path, tmp_path / "backup.json")      # backup taken here
    a = wallet.sign(b"payment 1: to alice")
    shutil.copy(tmp_path / "backup.json", wallet.state.path)      # backup restored
    b = wallet.sign(b"payment 2: to bob")

    assert a.counter == b.counter == 1                            # same one-time key
    assert a.signature != b.signature
    assert wallet.verify(b"payment 1: to alice", a.signature)     # both look fine alone
    assert wallet.verify(b"payment 2: to bob", b.signature)

    found = find_reuse([Observation(wallet.public_key, b"payment 1: to alice", a.signature),
                        Observation(wallet.public_key, b"payment 2: to bob", b.signature)])
    assert len(found) == 1
    assert (found[0].leaf_index, found[0].leaf_height) == (1, 253)
    assert set(found[0].signatures) == {a.signature, b.signature}


def test_detector_ignores_duplicates_stateless_and_other_keys(wallet, tmp_path):
    other = Wallet.create(tmp_path / "other", bytes(48), bytes([shrincs.UNBALANCED, 3]))
    a = wallet.sign(b"x")
    b = other.sign(b"y")            # same leaf position, different key: not reuse
    big = shrincs.sign(b"z", b"", wallet.secret_key, None)
    observed = [Observation(wallet.public_key, b"x", a.signature),
                Observation(wallet.public_key, b"x", a.signature),
                Observation(other.public_key, b"y", b.signature),
                Observation(wallet.public_key, b"z", big)]
    assert find_reuse(observed) == []


def test_detector_ignores_signatures_that_do_not_verify(wallet, rng):
    """Nobody should be able to make an honest key look reused by sending
    bytes that only have the right shape."""
    a = wallet.sign(b"honest payment")
    flipped = a.signature[:-1] + bytes([a.signature[-1] ^ 1])
    junk = a.signature[:18] + bytes(rng.getrandbits(8) for _ in range(len(a.signature) - 18))
    assert shrincs.parse_stateful(flipped) and shrincs.parse_stateful(junk)   # right shape
    observed = [Observation(wallet.public_key, b"honest payment", a.signature),
                Observation(wallet.public_key, b"honest payment", flipped),
                Observation(wallet.public_key, b"anything", junk)]
    assert find_reuse(observed) == []


def test_leftover_lock_fails_safe_and_can_be_cleared(wallet):
    import os
    os.close(wallet.state._lock())                    # a crash leaves the lock file behind
    again = Wallet(wallet.folder)
    assert again.sign(b"after crash").path == "stateless"
    assert again.state.lock_is_held() and again.state.peek() == 0
    again.state.break_lock()
    assert again.sign(b"recovered").counter == 0


def test_failed_save_falls_back_and_does_not_advance(wallet, monkeypatch):
    import os
    def refuse(*args, **kwargs):
        raise PermissionError("file is open elsewhere")
    monkeypatch.setattr(os, "replace", refuse)
    signed = wallet.sign(b"sync tool has the file open")
    monkeypatch.undo()
    assert signed.path == "stateless"
    assert wallet.state.peek() == 0 and not wallet.state.lock_is_held()
    assert not (wallet.folder / "count.json.tmp").exists()


def test_lost_count_cannot_be_started_again_from_zero(wallet):
    wallet.sign(b"first")
    wallet.state.path.unlink()
    with pytest.raises(FileExistsError):
        wallet.state.create()
    assert wallet.sign(b"still safe").path == "stateless"


def test_boolean_in_count_file_is_refused(wallet):
    wallet.state.path.write_text('{"pubkey": "%s", "next": true}' % wallet.public_key.hex())
    with pytest.raises(StateUnavailable):
        wallet.state.peek()


def test_bad_secret_key_is_refused_before_any_count_is_taken(wallet):
    key_file = wallet.folder / "secret.key"
    sk = key_file.read_bytes()
    key_file.write_bytes(sk[:64] + bytes([2]) + sk[65:])        # unknown tree shape
    with pytest.raises(shrincs.InvalidFxmssStructure):
        Wallet(wallet.folder)
    key_file.write_bytes(sk[:40])
    with pytest.raises(ValueError):
        Wallet(wallet.folder)
    assert wallet.state.peek() == 0


def test_failed_create_leaves_no_folder_behind(tmp_path):
    with pytest.raises(ValueError):
        Wallet.create(tmp_path / "big", SEED, bytes([shrincs.BALANCED, 21]))
    assert not (tmp_path / "big").exists()
