#!/usr/bin/env bash
set -euo pipefail
CC="clang --target=riscv64-unknown-elf -march=rv64g -mabi=lp64d -g"
run() {  # label  repo  scheme-dir  symbol-prefix
  local src=$2/crypto_kem/$3/clean
  for O in O0 O1 O2 O3 Os Oz; do
    local obj=reports/$1_poly_clang_$O.o
    $CC -$O -I "$src" -I "$2/common" -c "$src/poly.c" -o "$obj"
    for f in poly_tomsg poly_compress poly_frommsg; do
      printf '%-8s %-3s %-14s ' "$1" "$O" "$f"
      python3 analysis/taint.py --elf "$obj" --func "$4_$f" --ptr-args a1 \
        --out "reports/$1_${f}_clang_$O.json"
    done
  done
}
run vuln    PQClean-vuln kyber768   PQCLEAN_KYBER768_CLEAN
run patched PQClean      ml-kem-768 PQCLEAN_MLKEM768_CLEAN
