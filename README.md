![ACM Research Banner Light](https://github.com/ACM-Research/paperImplementations/assets/108421238/467a89e3-72db-41d7-9a25-51d2c589bfd9)

# Spring 2027 Paper Implementations

---

# BitQoin

## 📌 Project Summary
Bitcoin proves ownership with elliptic-curve signatures, which a large quantum computer could break. SHRINCS ([draft BIP 363](https://github.com/SHRINCS/shrincs-bip)) is a proposed replacement built only from the SHA-256 hash function. It offers a small signature (548 bytes and up) that depends on the wallet keeping a count of which one-time keys it has used, and a large one (5,777 bytes) that needs no count.

This project studies what happens when that count fails. So far it contains our own implementation of SHRINCS, checked byte for byte against the authors' reference; a basic wallet that keeps the count; and two reproduced failures: a lost count, which forces the large signature, and a count that goes backward, which makes the wallet sign two payments with the same one-time key.

## 🎯 Motivation
A one-time key must sign once. If a wallet uses the same one twice, anyone who sees both signatures may be able to forge the owner's signature. The network does not check for this, because each signature is valid on its own, and the wallet trusts its own saved count. A restored backup, a wallet copied to a second device, or a sync tool that puts back an older file all leave the wallet with a healthy-looking count that is too low.

A public review of the SHRINCS test network reports four keys where this has already happened (finding FND-020904 in [shrincs.review](https://github.com/shrincsnet/shrincs.review), blocks up to 3,095; read 24 December 2026, not yet re-checked by us). We want to know how quickly reuse can be spotted from public data and what the owner can do next.

## 🧩 Novelty
- **An independent second implementation**: written from the specification text and byte-identical to the authors' reference for keys and signatures. With only one implementation, nobody can tell whether the specification's text and its code agree; a second one checks that.
- **A tested wallet state layer**: the reference "performs no state management at all". Ours saves the count before signing and switches to the stateless signature whenever the count is missing, damaged or locked.
- **Rollback reproduced three ways**: a restored backup, a copied wallet and a stale sync each made the wallet reuse a one-time key, and in all three the wallet had no way to notice.
- **A reuse detector that needs only public data**: it takes public keys and signatures, with no access to the wallet, and counts only signatures that verify, so a made-up signature cannot make an honest key look reused. The nearest public work we found by reading the repositories (24 December 2026) is a one-off scan of confirmed blocks in the public review.

## 🧠 Methodology
1. **Dataset**: Uses the official SHRINCS test vectors from the [specification repository](https://github.com/SHRINCS/shrincs-bip) (6 key-generation and 6 signature cases, published as SHA-256 fingerprints), plus randomly generated cases signed by both our code and the authors' reference. Signatures for the failure experiments are produced by our own wallet on test keys. Planned: the BigQuery public Bitcoin dataset (`bigquery-public-data.crypto_bitcoin`) for realistic wallet spending patterns, and SHRINCS test-network blocks.
2. **Architecture**: SHRINCS specification version 0.2.0, in Python with no dependencies beyond the standard library
   - `shrincs/`: our implementation. WOTS+C one-time keys in an FXMSS tree for the small stateful signature; FORS and a five-layer XMSS hypertree (SLH-DSA with SHRINCS's parameters) for the large stateless one
   - `wallet/`: a single-key wallet that saves the count to disk before signing, falls back to the stateless signature when the count is missing, damaged or locked, and a detector that flags any one-time key appearing in two different valid signatures
   - `reference/`: the authors' implementation, unmodified, used as the answer key (see `reference/SOURCE.md`)
3. **Evaluation**:
   - Correctness: our keys and signatures must equal the reference's byte for byte, our code must reproduce the published test-vector fingerprints, and altered signatures must be rejected
   - State loss: delete the count, then confirm the wallet switches to the stateless signature and measure the size difference
   - Rollback: restore a backup, copy the wallet, and overwrite the count with a stale copy; confirm one-time key reuse occurs and the detector flags it, with a no-rollback control
4. **Metrics**:
   - Tests passing: 50 of 50 for our code, 63 of 63 for the reference suite (`runs/2026-12-24-our-tests.txt`, `runs/2026-12-24-reference-tests.txt`)
   - Test-vector fingerprints: both match (`runs/2026-12-24-reference-vectors.txt`)
   - Signature size: 548 bytes stateful (first signature) and 5,777 bytes stateless, a factor of 10.54 (`runs/2026-12-24-demo.txt`, `runs/2026-12-24-state_loss.txt`)
   - Rollback scenarios in which reuse occurred, the wallet did not notice, and the detector flagged it: 3 of 3, with no flag on the control (`runs/2026-12-24-rollback_reuse.txt`)

#### Additional Methodology:
- **How to run it**: install [uv](https://docs.astral.sh/uv/), then from this folder:
  - `uv run pytest` runs every test (a few minutes; the slowest tests sign through the reference)
  - `uv run python -m experiments.demo` makes a key, signs with both paths and verifies
  - `uv run python -m experiments.state_loss` and `uv run python -m experiments.rollback_reuse` reproduce the two failures
  - Inside `reference/`, `python -m unittest discover -s tests -t .` runs the authors' own tests (about 13 minutes)
- **Safety**: everything runs on test keys generated here. Nothing touches real funds or other people's keys.

## 🌍 Impact
If Bitcoin adopts a signature like SHRINCS, every wallet has to keep a count that must never go backward, and ordinary events such as restoring a backup break that rule silently. Our results put numbers on both failures. Losing the count costs 5,229 extra bytes on every later payment (5,777 against 548), and fees follow size. Rolling the count back causes key reuse that the wallet cannot see but an outside observer can, from public data alone. That points to where protection has to live: outside the wallet, watching the network. Wallet developers can use the state layer and its tests as a starting point, and the second implementation gives the specification's authors an independent check of their text.

#### Future Work
- **Alarm**: run the detector on SHRINCS test-network blocks and waiting payments, and measure how soon after the second signature a reuse is flagged.
- **Rescue**: once a reuse is flagged, move the coins to a fresh key, and measure how often that beats a simulated forger on our own test keys.
- **State reservation**: measure whether reserving one-time keys ahead improves recovery after a crash. McGrew et al. (2016) state that it does not address restored or copied state.
- **Realistic workload**: use spending patterns from the BigQuery public Bitcoin dataset to drive the experiments.

**Additional Sources:**
- SHRINCS specification and reference implementation, version 0.2.0 (licence CC0-1.0 or MIT): https://github.com/SHRINCS/shrincs-bip
- Authors' state-management guide: https://github.com/SHRINCS/shrincs-bip/blob/main/docs/state.md
- McGrew et al., State Management for Hash-Based Signatures (2016): https://ia.cr/2016/357
- NIST SP 800-208, Recommendation for Stateful Hash-Based Signature Schemes: https://csrc.nist.gov/pubs/sp/800/208/final
