#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <vector>

#include "adapting_container.hpp"

namespace roaring
{
class RoaringBitmap
{
   public:
    void insert(uint32_t x);
    void remove(uint32_t x);
    bool contains(uint32_t x) const;
    size_t container_count() const;

    friend RoaringBitmap operator|(const RoaringBitmap& l_map, const RoaringBitmap& r_map);

   private:
    struct IndexedContainer
    {
        AdaptingContainer container;
        uint16_t id;
    };

    std::vector<IndexedContainer> m_vec;

    // deduced return types must stay in the header to be usable from other files
    auto find_container(uint16_t x_id)
    {
        return std::ranges::lower_bound(m_vec, x_id, {}, &IndexedContainer::id);
    }

    auto find_container(uint16_t x_id) const
    {
        return std::ranges::lower_bound(m_vec, x_id, {}, &IndexedContainer::id);
    }

    IndexedContainer& operator[](size_t idx)
    {
        return m_vec[idx];
    }

    const IndexedContainer& operator[](size_t idx) const
    {
        return m_vec[idx];
    }

    friend IndexedContainer operator|(const IndexedContainer& l, const IndexedContainer& r);

    void insert_container(IndexedContainer container);
};
} // namespace roaring
