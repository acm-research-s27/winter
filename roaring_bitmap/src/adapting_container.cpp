#include "adapting_container.hpp"

#include <type_traits>
#include <utility>

namespace roaring
{
namespace
{
// largest cardinality stored as a sorted array, anything above it is a bitmap
constexpr size_t MAX_ARRAY_CARDINALITY{4096};

ArrayContainer merge_arrays(const ArrayContainer& arr1, const ArrayContainer& arr2)
{
    ArrayContainer res;

    size_t l{0};
    size_t r{0};
    size_t l_n = arr1.cardinality();
    size_t r_n = arr2.cardinality();

    while (l < l_n || r < r_n)
    {
        if (l == l_n)
        {
            res.insert(arr2[r++]);
        }
        else if (r == r_n)
        {
            res.insert(arr1[l++]);
        }
        else if (arr1[l] < arr2[r])
        {
            res.insert(arr1[l++]);
        }
        else if (arr2[r] < arr1[l])
        {
            res.insert(arr2[r++]);
        }
        else
        {
            res.insert(arr1[l]);
            ++l;
            ++r;
        }
    }

    return res;
}

ArrayContainer map_to_array(const Bitmap& map)
{
    ArrayContainer res;
    res.reserve(map.cardinality());

    for (auto i{0zu}; i < map.size(); ++i)
    {
        if (map.contains(static_cast<uint16_t>(i)))
        {
            res.insert(static_cast<uint16_t>(i));
        }
    }

    return res;
}
} // namespace

AdaptingContainer::AdaptingContainer(uint16_t x)
{
    insert(x);
}

void AdaptingContainer::alternate_container()
{
    // smartly alternate so check current variant
    // don't place limitations in the function, let user decide when the right time to switch is

    // case 1: sparse -> dense
    if (std::holds_alternative<ArrayContainer>(m_container))
    {
        auto p_bits = std::make_unique<Bitmap>();
        const auto& array_ref = std::get<ArrayContainer>(m_container);
        for (const auto x : array_ref)
        {
            // transfer to bitmap
            p_bits->insert(x);
        }

        // switch variant container
        m_container = std::move(p_bits);
    }
    // case 2: dense -> sparse
    else
    {
        // transfer data
        const auto& ref_to_p_bitset = std::get<std::unique_ptr<Bitmap>>(m_container);

        ArrayContainer arr_container;
        arr_container.reserve(ref_to_p_bitset->cardinality());

        for (auto i{0zu}; i < ref_to_p_bitset->size(); ++i)
        {
            if (ref_to_p_bitset->contains(static_cast<uint16_t>(i)))
            {
                arr_container.insert(static_cast<uint16_t>(i));
            }
        }

        // switch variant container
        m_container = std::move(arr_container);
    }
}

// can use std::visit
void AdaptingContainer::insert(uint16_t x)
{
    // determine active variant
    // delegate insertion per each insert's method
    // important step: if cardinality exceeds limit then switch container

    // wondering if considering cardinality AND range is important here
    // because low cardinality could be sparse or dense depending on RANGE

    if (std::holds_alternative<ArrayContainer>(m_container))
    {
        auto& container = std::get<ArrayContainer>(m_container);
        container.insert(x);

        if (container.cardinality() > MAX_ARRAY_CARDINALITY)
        {
            this->alternate_container();
        }
    }
    else
    {
        auto& container = std::get<std::unique_ptr<Bitmap>>(m_container);
        container->insert(x);
    }
}

void AdaptingContainer::remove(uint16_t x)
{
    if (std::holds_alternative<std::unique_ptr<Bitmap>>(m_container))
    {
        auto& p_container = std::get<std::unique_ptr<Bitmap>>(m_container);

        p_container->remove(x);

        if (p_container->cardinality() <= MAX_ARRAY_CARDINALITY)
        {
            this->alternate_container();
        }
    }
    else
    {
        auto& container = std::get<ArrayContainer>(m_container);
        container.remove(x);
    }
}

bool AdaptingContainer::contains(uint16_t x) const
{
    return std::visit(
        [x](const auto& container)
        {
            using T = std::remove_cvref_t<decltype(container)>;

            if constexpr (std::is_same_v<T, ArrayContainer>)
            {
                return container.contains(x);
            }
            else
            {
                return container->contains(x);
            }
        },
        m_container);
}

size_t AdaptingContainer::cardinality() const
{
    return std::visit(
        [](const auto& container)
        {
            using T = std::remove_cvref_t<decltype(container)>;

            if constexpr (std::is_same_v<T, ArrayContainer>)
            {
                return container.cardinality();
            }
            else
            {
                return container->cardinality();
            }
        },
        m_container);
}

bool AdaptingContainer::empty() const
{
    return cardinality() == 0;
}

bool AdaptingContainer::is_dense() const
{
    return std::holds_alternative<std::unique_ptr<Bitmap>>(m_container);
}

AdaptingContainer AdaptingContainer::clone() const
{
    AdaptingContainer result;
    if (is_dense())
    {
        result.m_container = std::make_unique<Bitmap>(*std::get<std::unique_ptr<Bitmap>>(m_container));
    }
    else
    {
        result.m_container = std::get<ArrayContainer>(m_container);
    }
    return result;
}

AdaptingContainer operator|(const AdaptingContainer& l, const AdaptingContainer& r)
{
    using pBitmap = std::unique_ptr<Bitmap>;

    AdaptingContainer adapting_container;
    bool left_is_bitmap = std::holds_alternative<pBitmap>(l.m_container);
    bool right_is_bitmap = std::holds_alternative<pBitmap>(r.m_container);

    if (left_is_bitmap and right_is_bitmap)
    {
        const auto& l_map = *std::get<pBitmap>(l.m_container);
        const auto& r_map = *std::get<pBitmap>(r.m_container);

        adapting_container.m_container = std::make_unique<Bitmap>(l_map | r_map);
    }
    else if (left_is_bitmap != right_is_bitmap)
    {
        const ArrayContainer* p_array;
        const Bitmap* p_bitmap;
        if (!left_is_bitmap)
        {
            p_array = &std::get<ArrayContainer>(l.m_container);
            p_bitmap = std::get<pBitmap>(r.m_container).get();
        }
        else
        {
            p_array = &std::get<ArrayContainer>(r.m_container);
            p_bitmap = std::get<pBitmap>(l.m_container).get();
        }

        auto the_container = std::make_unique<Bitmap>(*p_bitmap);
        for (uint16_t value : *p_array)
        {
            the_container->insert(value);
        }

        adapting_container.m_container = std::move(the_container);
    }
    else
    {
        // last algo, array vs. array
        const auto& arr1 = std::get<ArrayContainer>(l.m_container);
        const auto& arr2 = std::get<ArrayContainer>(r.m_container);

        if (arr1.cardinality() + arr2.cardinality() <= MAX_ARRAY_CARDINALITY)
        {
            ArrayContainer arr = merge_arrays(arr1, arr2);
            adapting_container.m_container = std::move(arr);
        }
        else
        {
            // filled on the heap, so only the pointer moves; insert ignores duplicates, so no merge needed
            auto p_bitmap = std::make_unique<Bitmap>();
            for (uint16_t value : arr1)
            {
                p_bitmap->insert(value);
            }
            for (uint16_t value : arr2)
            {
                p_bitmap->insert(value);
            }

            if (p_bitmap->cardinality() <= MAX_ARRAY_CARDINALITY)
            {
                adapting_container.m_container = map_to_array(*p_bitmap);
            }
            else
            {
                adapting_container.m_container = std::move(p_bitmap);
            }
        }
    }

    return adapting_container;
}
} // namespace roaring
