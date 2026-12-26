# Roaring Bitmap (seed implementation for MorphBook)

From-scratch C++26 reproduction of:

> S. Chambi, D. Lemire, O. Kaser, R. Godin. *Better Bitmap Performance with Roaring Bitmaps.*
> https://arxiv.org/abs/1402.6407 ([PDF](https://arxiv.org/pdf/1402.6407))

The purpose is to implement the data structure and algorithms from the paper by hand,
with no external dependencies, as a seed for MorphBook.

## Requirements

- CMake ≥ 3.25
- A C++26-capable compiler (tested with GCC 15.2 and Clang 21.1)

## Build

```sh
# Debug (default)
cmake -S . -B build/debug -DCMAKE_BUILD_TYPE=Debug
cmake --build build/debug

# Release (use for benchmarks)
cmake -S . -B build/release -DCMAKE_BUILD_TYPE=Release
cmake --build build/release

# Clang instead of GCC
cmake -S . -B build/clang -DCMAKE_CXX_COMPILER=clang++
```

## Tests and benchmarks

`test_roaring` and `benchmark` are only built once `tests/test_roaring.cpp` and
`benchmarks/benchmark.cpp` are non-empty (each needs its own `main`).

```sh
ctest --test-dir build/debug --output-on-failure
./build/release/benchmark
```

## Layout

```
include/    bitmap.hpp, array_container.hpp, adapting_container.hpp, roaring_bitmap.hpp
src/        matching .cpp for each header        -> static library `roaring`
tests/      test_roaring.cpp                    -> `test_roaring` (registered with CTest)
benchmarks/ benchmark.cpp                       -> `benchmark`
```
