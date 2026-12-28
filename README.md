![ACM Research Banner Light](https://github.com/ACM-Research/paperImplementations/assets/108421238/467a89e3-72db-41d7-9a25-51d2c589bfd9)

# CTRL-V: Constant-Time Auditing of Post-Quantum Cryptography Binaries on RISC-V

## 📌 Project Summary
Talk about what this research is.

Cryptographic code should take the same time to run whatever the secret is. Otherwise, an attacker can learn the secret by measuring time. Developers write C code with this in mind, but the compiler decides which instructions actually run. CTRL-V checks the compiled program instead of only the source. This first version (v0.1) compiles Kyber / ML-KEM, a post-quantum key exchange standard, for RISC-V and follows secret data through the machine code. It flags instructions that could reveal that data through timing.

**Main result:** in a version of Kyber768 from before the KyberSlash fix, Clang 18.1.3 kept a division on secret data in two functions, but only at `-Oz`. In the fixed ML-KEM-768 code, the tool found none.


## 🎯 Motivation
Talk about your motivation.

Two real attacks inspired this project:
- **KyberSlash:** Kyber code divided a secret value by a constant. Division can take a different time for different inputs, and researchers used this to recover secret keys.
- **Clangover (CVE-2024-37880):** the C code avoided secret-dependent branches, but Clang could add one during compilation.

In both cases, the compiler's output decides whether there is a leak, so reading the source is not enough.

## 🧩 Novelty

Earlier work has already studied how compilers affect constant-time code. Our contribution is a small, reproducible study with a specific focus:
- **RISC-V focus**: We check Kyber / ML-KEM machine code built for 64-bit RISC-V.
- **Before-and-after comparison**: We run the same checks on code from before and after the KyberSlash fix, at six optimization levels.
- **Source or compiler?**: We check each finding by hand to see whether the problem was already in the C code or was added by the compiler.

## 🧠 Methodology

1. **Dataset**: Uses `poly.c` from [PQClean](https://github.com/PQClean/PQClean), giving 36 results (2 versions x 6 optimization levels x 3 functions)
   - Before the fix: Kyber768, commit `719b509`
   - After the fix: ML-KEM-768, commit `0586a82`
   - Functions: `poly_tomsg`, `poly_compress`, `poly_frommsg`
2. **Architecture**: `analysis/taint.py`, a static taint analysis tool built with Capstone and pyelftools
   - Marks the function's secret input as "tainted"
   - Follows tainted data through registers and memory
   - Flags divisions, branches and memory addresses that depend on it
3. **Evaluation**:
   - Compiled with Clang 18.1.3 for `rv64g` at `-O0`, `-O1`, `-O2`, `-O3`, `-Os` and `-Oz`
   - Counted division instructions separately with `objdump` to check that the tool missed none in `poly.c`
   - Compared each finding with the disassembly and the C source
4. **Metrics**:
   - Number of findings per version, function and optimization level
   - Whether each finding is also present in the source

| Version | `-O0` to `-O3`, `-Os` | `-Oz` |
|---|---|---|
| Before the fix | 0 findings | 2 findings |
| After the fix | 0 findings | 0 findings |

Both findings are `divuw` instructions, one in `poly_tomsg` and one in `poly_compress`. Both divisions are in the C source, so the compiler did not create them. At the other levels, Clang replaced them with instructions that do not divide.

#### Additional Methodology:
- **Test program**: `repro/leak.c` contains a known division, used to confirm that the tool works before running it on real code.
- **Limits**: We have not measured timing on hardware, so these are possible leaks, not proven ones. The tool checks one function at a time and does not follow function calls, so 0 findings does not prove the code is safe.

## 🌍 Impact
The same C code can be safer or riskier depending on one compiler setting. Here, the risky division appeared only at `-Oz`, the setting for the smallest programs, which matters for small devices with little memory. Checking the compiled code at every setting a project ships with can catch problems that testing one setting would miss.

#### Future Work

- **More compilers**: Repeat the study with GCC and other Clang versions.
- **Hardware testing**: Measure timing on a real RISC-V board to see which findings are real leaks.
- **More code**: Add `polyvec.c`, maintained libraries such as [mlkem-native](https://github.com/pq-code-package/mlkem-native), and the ML-DSA signature standard.
- **Better analysis**: Follow data across function calls and loops.

**Additional Sources:**
- [KyberSlash: Exploiting secret-dependent division timings in Kyber implementations](https://eprint.iacr.org/2024/1049)
- [Clangover proof of concept](https://github.com/antoonpurnal/clangover) and [CVE-2024-37880](https://nvd.nist.gov/vuln/detail/CVE-2024-37880)
- [Breaking Bad: How Compilers Break Constant-Time Implementations](https://arxiv.org/abs/2410.13489)
- [Verifying constant-time code with RISC-V Zkt and Dynamic Taint Analysis](https://ches.iacr.org/2022/taser/TASER22-saarinen.pdf)
