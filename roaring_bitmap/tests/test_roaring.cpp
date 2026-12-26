#include "roaring_bitmap.hpp"

#include <cstdint>
#include <print>
#include <source_location>

namespace
{
using roaring::AdaptingContainer;
using roaring::RoaringBitmap;

int failures{0};

// not assert(): that compiles to nothing in Release builds
void check(bool ok, std::source_location loc = std::source_location::current())
{
    if (!ok)
    {
        ++failures;
        std::println("FAIL {}:{} in {}", loc.file_name(), loc.line(), loc.function_name());
    }
}

void insert_into_empty()
{
    RoaringBitmap r_map;
    check(!r_map.contains(66000));

    r_map.insert(66000);
    check(r_map.contains(66000));
    check(!r_map.contains(66000 - 65536)); // same low bits, different container
}

void insert_duplicates()
{
    RoaringBitmap r_map;
    r_map.insert(66000);
    r_map.insert(66000);
    check(r_map.contains(66000));
    check(r_map.container_count() == 1);

    // a single remove must be enough
    r_map.remove(66000);
    check(!r_map.contains(66000));

    AdaptingContainer container{5};
    container.insert(5);
    check(container.cardinality() == 1);
}

void insert_nonconsecutive_containers()
{
    RoaringBitmap r_map;
    // out of order, so containers are also inserted at the front and in the middle
    for (uint32_t id : {9u, 2u, 500u, 5u})
    {
        r_map.insert((id << 16) | id);
    }
    check(r_map.container_count() == 4);

    for (uint32_t id : {2u, 5u, 9u, 500u})
    {
        check(r_map.contains((id << 16) | id));
        check(!r_map.contains((id << 16) | (id + 1)));
    }
    for (uint32_t id : {0u, 3u, 7u, 501u})
    {
        check(!r_map.contains((id << 16) | id));
    }
}

void remove_nonexistent()
{
    RoaringBitmap r_map;
    r_map.remove(42); // empty bitmap
    check(!r_map.contains(42));

    r_map.insert(42);
    r_map.remove(43);         // container exists, value does not
    r_map.remove(42 + 65536); // container does not exist
    check(r_map.contains(42));
    check(!r_map.contains(43));
    check(r_map.container_count() == 1);
}

void erase_emptied_container()
{
    AdaptingContainer container{7};
    check(!container.empty());
    container.remove(7);
    check(container.empty());

    RoaringBitmap r_map;
    r_map.insert(1u << 16);
    r_map.insert(2u << 16);
    r_map.insert(3u << 16);

    check(r_map.container_count() == 3);

    r_map.remove(2u << 16);
    check(r_map.container_count() == 2);
    check(r_map.contains(1u << 16));
    check(!r_map.contains(2u << 16));
    check(r_map.contains(3u << 16));

    r_map.insert(2u << 16);
    check(r_map.contains(2u << 16));
    check(r_map.container_count() == 3);
}

// Values are multiples of 3, so the gaps between them can be checked too.
constexpr uint32_t dense_count{4097};
constexpr uint32_t dense_base{7u << 16};

void check_multiples_of_3(const RoaringBitmap& r_map, uint32_t first, uint32_t last)
{
    for (uint32_t i{0}; i < dense_count; ++i)
    {
        check(r_map.contains(dense_base + i * 3) == (i >= first && i < last));
        check(!r_map.contains(dense_base + i * 3 + 1));
    }
}

void convert_to_dense()
{
    RoaringBitmap r_map;
    AdaptingContainer container{0};
    for (uint32_t i{0}; i < dense_count; ++i)
    {
        r_map.insert(dense_base + i * 3);
        container.insert(static_cast<uint16_t>(i * 3));
        check(container.cardinality() == i + 1);
        check(container.is_dense() == (i + 1 > 4096));
    }
    check_multiples_of_3(r_map, 0, dense_count);

    r_map.insert(dense_base); // duplicate while dense
    container.insert(0);
    check(container.cardinality() == dense_count);
    check_multiples_of_3(r_map, 0, dense_count);
}

void convert_back_to_sparse()
{
    RoaringBitmap r_map;
    AdaptingContainer container{0};
    for (uint32_t i{0}; i < dense_count; ++i)
    {
        r_map.insert(dense_base + i * 3);
        container.insert(static_cast<uint16_t>(i * 3));
    }
    check(container.is_dense());

    // the first removal crosses the threshold (4097 -> 4096), the rest run while sparse
    for (uint32_t i{0}; i < 100; ++i)
    {
        r_map.remove(dense_base + i * 3);
        container.remove(static_cast<uint16_t>(i * 3));
        check(container.cardinality() == dense_count - i - 1);
        check(!container.is_dense());
        if (i == 0)
        {
            check_multiples_of_3(r_map, 1, dense_count);
        }
    }
    check_multiples_of_3(r_map, 100, dense_count);
}

void boundary_values()
{
    RoaringBitmap r_map;
    const auto values = {uint32_t{0}, uint32_t{65535}, uint32_t{65536}, UINT32_MAX};

    // each value on its own, so one cannot hide a mix-up with another
    for (uint32_t x : values)
    {
        r_map.insert(x);
        for (uint32_t y : values)
        {
            check(r_map.contains(y) == (x == y));
        }
        r_map.remove(x);
        check(!r_map.contains(x));
    }

    for (uint32_t x : values)
    {
        r_map.insert(x);
    }
    for (uint32_t x : values)
    {
        check(r_map.contains(x));
    }
    check(!r_map.contains(1));
    check(!r_map.contains(65534));
    check(!r_map.contains(65537));
    check(!r_map.contains(UINT32_MAX - 1));
}

void union_container_ids()
{
    RoaringBitmap empty, left, right;
    left.insert(1);
    right.insert(65538);
    auto distinct = left | right;
    check(distinct.container_count() == 2);
    check(distinct.contains(1) && distinct.contains(65538));
    check(!distinct.contains(2) && !distinct.contains(65537));

    check((empty | empty).container_count() == 0);
    left.insert(65539);
    left.insert(196611);
    right.insert(131077);
    for (auto result : {&left, &right})
    {
        auto forward = empty | *result;
        auto reverse = *result | empty;
        check(forward.container_count() == result->container_count());
        check(reverse.container_count() == result->container_count());
        for (uint32_t value : {1u, 65538u, 65539u, 131077u, 196611u})
        {
            check(forward.contains(value) == result->contains(value));
            check(reverse.contains(value) == result->contains(value));
        }
    }
    auto verify = [&](RoaringBitmap result)
    {
        check(result.container_count() == 4);
        for (uint32_t value : {1u, 65538u, 65539u, 131077u, 196611u})
        {
            check(result.contains(value));
            result.remove(value);
        }
        check(result.container_count() == 0);
        check(left.contains(1) && left.contains(65539) && left.contains(196611));
        check(right.contains(65538) && right.contains(131077));
        check(!left.contains(65538) && !right.contains(65539));
    };
    verify(left | right);
    verify(right | left);
}

void union_arrays()
{
    AdaptingContainer left{2}, right{1};
    left.insert(3);
    right.insert(3);
    auto result = left | right;
    check(result.cardinality() == 3 && !result.is_dense());
    check(result.contains(1) && result.contains(2) && result.contains(3));
    result.remove(3);
    check(left.contains(3) && right.contains(3));
    check(left.cardinality() == 2 && right.cardinality() == 2);
}

void union_density()
{
    AdaptingContainer left, right;
    for (uint16_t i{0}; i < 4096; ++i)
    {
        left.insert(i);
    }
    right.insert(4095);
    auto sparse = left | right;
    check(sparse.cardinality() == 4096 && !sparse.is_dense());
    right.insert(4096);
    auto dense = left | right;
    check(dense.cardinality() == 4097 && dense.is_dense());
    for (uint16_t i{0}; i < 4097; ++i)
    {
        check(sparse.contains(i) == (i < 4096));
        check(dense.contains(i));
    }
    right.insert(65535);
    auto verify = [&](AdaptingContainer result)
    {
        check(result.is_dense() && result.cardinality() == 4098);
        for (uint16_t i{0}; i < 4097; ++i)
        {
            check(result.contains(i));
        }
        check(result.contains(65535));
        result.remove(4095);
        result.remove(65535);
        result.insert(5000);
        check(dense.cardinality() == 4097 && dense.contains(4095));
        check(right.cardinality() == 3 && right.contains(4095) && right.contains(65535));
        check(!dense.contains(65535) && !dense.contains(5000) && !right.contains(5000));
    };
    verify(dense | right);
    verify(right | dense);

    auto other_dense = left | right;
    verify(dense | other_dense);
    check(other_dense.cardinality() == 4098 && other_dense.contains(65535));
}

void union_unmatched_bitmap_ownership()
{
    RoaringBitmap left, right;
    for (uint32_t i{0}; i < dense_count; ++i)
    {
        left.insert(dense_base + i * 3);
        right.insert(65536 + i * 3);
    }
    auto verify = [&](RoaringBitmap result)
    {
        check(result.container_count() == 2);
        for (uint32_t base : {dense_base, uint32_t{65536}})
        {
            for (uint32_t i{0}; i < dense_count; ++i)
            {
                check(result.contains(base + i * 3));
            }
            result.insert(base + 1);
            result.remove(base);
            check(!result.contains(base) && result.contains(base + 1));
        }
        check_multiples_of_3(left, 0, dense_count);
        for (uint32_t i{0}; i < dense_count; ++i)
        {
            check(right.contains(65536 + i * 3));
            check(!right.contains(65536 + i * 3 + 1));
        }
        check(left.container_count() == 1 && right.container_count() == 1);
    };
    verify(left | right);
    verify(right | left);
}
} // namespace

int main()
{
    insert_into_empty();
    insert_duplicates();
    insert_nonconsecutive_containers();
    remove_nonexistent();
    erase_emptied_container();
    convert_to_dense();
    convert_back_to_sparse();
    boundary_values();
    union_container_ids();
    union_arrays();
    union_density();
    union_unmatched_bitmap_ownership();

    std::println("{}", failures == 0 ? "all tests passed" : "some tests failed");
    return failures == 0 ? 0 : 1;
}
