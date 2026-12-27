![ACM Research Banner Light](https://github.com/ACM-Research/paperImplementations/assets/108421238/467a89e3-72db-41d7-9a25-51d2c589bfd9)

# Roaring Bitmaps from Scratch

## 📌 Project Summary
A C++26 implementation of the core ideas in [*Better Bitmap Performance with Roaring Bitmaps*](https://arxiv.org/abs/1402.6407) (Chambi, Lemire, Kaser, Godin), written by hand with no external dependencies.

A Roaring bitmap stores a set of 32-bit integers. It supports insert, remove, lookup and union, and picks a storage format for each part of the set based on how full that part is.

## 🎯 Motivation
A plain bitmap wastes memory when its values are spread out: storing only the number 4 billion takes about 500 MB. A sorted array is small for a few values, but grows large and slow to update as the set fills up. Roaring uses each one where it works best.

This project is also a starting point for MorphBook, an adaptive order book for high-frequency trading. Both rest on the same idea: change the data structure as the data changes.

## 🧩 Novelty
The design comes from the paper. Its key ideas are:
- **Two container types**: sparse chunks are sorted arrays, and dense chunks are bitmaps.
- **Automatic switching**: a chunk changes format as values are added or removed.

## 🧠 Methodology
1. **Split**: The high 16 bits of each value choose a container, and the low 16 bits are stored inside it.
2. **Store**: A container with up to 4096 values is a sorted array. Above that, it becomes a 65,536-bit (8 KB) bitmap.
3. **Union**: Containers are matched by their high bits, then combined with a method suited to their formats.
4. **Evaluation**: Tests cover duplicates, removals, format switching, boundary values and unions. There are no published benchmarks yet.

## 🚀 Try It
Requires CMake 3.25+ and a C++26 compiler (tested with GCC 15.2 and Clang 21.1).

```sh
cd roaring_bitmap
cmake -S . -B build/debug
cmake --build build/debug
./build/debug/main                                  # example program
ctest --test-dir build/debug --output-on-failure    # tests
```

See the [library README](roaring_bitmap/README.md) for release builds and code layout.

## 🌍 Impact
Most programs pick a data structure once and keep it. That works while the data stays predictable, but as it grows or gets noisy, a poor fit can waste memory and slow things down.

Adaptive structures adjust instead. A self-balancing tree is a familiar example: it reshapes itself as values arrive so that lookups stay fast. Roaring bitmaps go a step further and change the storage format itself, which helps databases and search engines filter and combine large sets quickly.

MorphBook aims to bring this to live market data, where activity can surge without warning. The goal is to avoid the bottlenecks and overhead of a fixed design, possibly with a machine learning model helping to decide when to adapt.

#### Future Work
- Add intersection, the paper's other main set operation.
- Benchmark memory use and speed against plain bitmaps and sorted arrays.
- Carry the idea into MorphBook. Roaring switches formats at a fixed 4096 values, the point where an array and a bitmap use the same memory. MorphBook will store orders instead of integers, and explore switching on other signals, such as market volatility over time. Unlike a simple count, these signals are noisy and hard to predict.
- Explore a machine learning model that predicts when MorphBook should switch structures. It would need to be fast enough that predicting costs less time than switching saves.
