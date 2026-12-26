"""Layer-by-layer differential tests: each of our building blocks must return
exactly what the reference returns for the same random input."""

from conftest import rand_bytes

from shrincs import params as P
from shrincs.hashes import Hasher, adrs, base_2b, h_msg_sf, h_msg_sl, prf_msg_sf, prf_msg_sl
from shrincs import wots


def test_constants_match_reference(ref):
    for name in dir(P):
        if name.isupper() and hasattr(ref, name):
            assert getattr(P, name) == getattr(ref, name), name
    assert P.SHRINCS_SF_SIGNATURE_SIZE_MIN == 548
    assert P.SHRINCS_SL_SIGNATURE_SIZE == 5777


def test_base_2b(ref, rng):
    for _ in range(3000):
        b = rng.randint(1, 20)
        out_len = rng.randint(1, 40)
        x = rand_bytes(rng, rng.randint(0, 48))
        assert base_2b(x, b, out_len) == ref.base_2b(x, b, out_len)


def test_tweakable_hashes(ref, rng):
    for _ in range(500):
        pk_seed = rand_bytes(rng, 16)
        hs = Hasher(pk_seed)
        h, i = rng.randrange(256), rng.randrange(2**64)
        a, b, c = (rng.randrange(2**32) for _ in range(3))
        m16, m32 = rand_bytes(rng, 16), rand_bytes(rng, 32)
        assert hs.th(adrs(h, i, P.SL_WOTS_TW_HASH, a, b, c), m16) == ref.F(pk_seed, ref.WotsTwHash(h, i, a, b, c), m16)
        assert hs.th(adrs(h, i, P.SF_WOTS_C_HASH, 0, b, c), m16) == ref.F(pk_seed, ref.WotsCHash(h, i, b, c), m16)
        assert hs.th(adrs(h, i, P.SL_FORS_TREE, a, b, c), m32) == ref.H(pk_seed, ref.ForsTree(h, i, a, b, c), m32)
        assert hs.th(adrs(h, i, P.SL_XMSS_TREE, 0, b, c), m32) == ref.H(pk_seed, ref.XmssTree(h, i, b, c), m32)
        assert hs.th(adrs(h, i, P.SF_FXMSS_TREE), m32) == ref.H(pk_seed, ref.FxmssTree(h, i), m32)
        assert hs.th(adrs(h, i, P.SL_FORS_PRF, a, 0, c), m16) == ref.PRF(pk_seed, m16, ref.ForsPrf(h, i, a, c))
        counter = rng.randrange(2**16)
        assert hs.h_grind(h, i, m32, counter) == ref.H_grind(pk_seed, ref.WotsCGrind(h, i), m32, counter)


def test_message_hashes(ref, rng):
    for _ in range(500):
        R, pk_seed, root, sk_prf = (rand_bytes(rng, 16) for _ in range(4))
        M = rand_bytes(rng, rng.randint(0, 200))
        lh, li = rng.randrange(255), rng.randrange(2**32)
        assert h_msg_sl(R, pk_seed, root, M) == ref.H_msg_sl(R, pk_seed, root, M)
        assert h_msg_sf(R, pk_seed, root, lh, li, M) == ref.H_msg_sf(R, pk_seed, root, lh, li, M)
        assert prf_msg_sl(sk_prf, R, M) == ref.PRF_msg_sl(sk_prf, R, M)
        assert prf_msg_sf(sk_prf, pk_seed, lh, li, M) == ref.PRF_msg_sf(sk_prf, pk_seed, lh, li, M)


def test_wots_c(ref, rng):
    for _ in range(40):
        sk_seed, pk_seed, digest = rand_bytes(rng, 16), rand_bytes(rng, 16), rand_bytes(rng, 32)
        hs = Hasher(pk_seed)
        h, i = rng.randrange(255), rng.randrange(2**32)
        shape, depth = rng.randrange(2), rng.randrange(1, 256)
        pk = wots.wots_c_pubkey(hs, sk_seed, h, i, shape, depth)
        assert pk == ref.wots_c_pubkey_gen(sk_seed, pk_seed, h, i, shape, depth)
        sig = wots.wots_c_sign(hs, digest, sk_seed, h, i, shape, depth)
        assert sig == ref.wots_c_sign(digest, sk_seed, pk_seed, h, i, shape, depth)
        assert wots.wots_c_pubkey_from_sig(hs, sig, digest, h, i) == pk
        counter, idx = wots.wots_c_grind(hs, digest, h, i)
        assert sum(idx) == 240 and counter == int.from_bytes(sig[:2], "big")
        assert (counter, idx) == ref.wots_c_grind_to_constant_sum(pk_seed, digest, h, i)


def test_wots_c_rejects_counter_with_wrong_sum(rng):
    hs = Hasher(rand_bytes(rng, 16))
    digest = rand_bytes(rng, 32)
    sig = wots.wots_c_sign(hs, digest, rand_bytes(rng, 16), 200, 1, 0, 55)
    good = int.from_bytes(sig[:2], "big")
    bad = next(c for c in range(2**16) if c != good and wots.wots_c_indexes(hs, digest, 200, 1, c) is None)
    assert wots.wots_c_pubkey_from_sig(hs, bad.to_bytes(2, "big") + sig[2:], digest, 200, 1) is None


def test_wots_tw(ref, rng):
    for _ in range(25):
        sk_seed, pk_seed, msg = (rand_bytes(rng, 16) for _ in range(3))
        hs = Hasher(pk_seed)
        layer, tree, kp = rng.randrange(5), rng.randrange(2**36), rng.randrange(512)
        assert wots.wots_tw_indexes(msg) == ref.wots_tw_message_to_indexes(msg)
        pk = wots.wots_tw_pubkey(hs, sk_seed, layer, tree, kp)
        assert pk == ref.wots_tw_pubkey_gen(sk_seed, pk_seed, layer, tree, kp)
        sig = wots.wots_tw_sign(hs, msg, sk_seed, layer, tree, kp)
        assert sig == ref.wots_tw_sign(msg, sk_seed, pk_seed, layer, tree, kp)
        assert wots.wots_tw_pubkey_from_sig(hs, sig, msg, layer, tree, kp) == pk
