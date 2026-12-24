#include "roaring_bitmap.hpp"

#include <cstdint>
#include <print>
#include <source_location>

namespace
{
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

    std::println("{}", failures == 0 ? "all tests passed" : "some tests failed");
    return failures == 0 ? 0 : 1;
}
