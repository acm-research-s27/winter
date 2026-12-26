#include "adapting_container.hpp"
#include <type_traits>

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
