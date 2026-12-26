#include "adapting_container.hpp"

#include <type_traits>
#include <utility>

namespace
{
ArrayContainer merge_algorithm(const ArrayContainer& arr1, const ArrayContainer& arr2)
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

Bitmap arrays_to_map(const ArrayContainer& arr1, const ArrayContainer& arr2)
{
    Bitmap res;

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
    for (auto i{0zu}; i < map.size(); ++i)
    {
        if (map.contains(i))
        {
            res.insert(i);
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
            if (ref_to_p_bitset->contains(i))
            {
                arr_container.insert(i);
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

    static constexpr int to_dense_threshold = 4096;

    if (std::holds_alternative<ArrayContainer>(m_container))
    {
        auto& container = std::get<ArrayContainer>(m_container);
        container.insert(x);

        if (container.cardinality() > to_dense_threshold)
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
    static constexpr int to_sparse_threshold = 4096;

    if (std::holds_alternative<std::unique_ptr<Bitmap>>(m_container))
    {
        auto& p_container = std::get<std::unique_ptr<Bitmap>>(m_container);

        p_container->remove(x);

        if (p_container->cardinality() <= to_sparse_threshold)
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

        if (arr1.cardinality() + arr2.cardinality() <= 4096)
        {
            ArrayContainer arr = merge_algorithm(arr1, arr2);
            adapting_container.m_container = arr;
        }
        else
        {
            ArrayContainer array_container;
            Bitmap b_map = arrays_to_map(arr1, arr2);

            if (b_map.cardinality() <= 4096)
            {
                array_container = map_to_array(b_map);
                adapting_container.m_container = std::move(array_container);
            }
            else
            {
                adapting_container.m_container = std::make_unique<Bitmap>(b_map);
            }
        }
    }

    return adapting_container;
}
