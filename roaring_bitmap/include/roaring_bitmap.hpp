#pragma once
#include "adapting_container.hpp"
#include <algorithm>
#include <functional>
#include <utility>

class RoaringBitmap
{
   public:
    void insert(uint32_t x);
    void remove(uint32_t x);
    bool contains(uint32_t x) const;
    size_t container_count() const;

   private:
    struct IndexedContainer
    {
        AdaptingContainer container;
        uint16_t id;
    };

    std::vector<IndexedContainer> m_vec;

    std::pair<uint16_t, uint16_t> decompose(uint32_t big_x) const;

    auto find_container(uint16_t x_id)
    {
        return std::ranges::lower_bound(m_vec, x_id, {}, &IndexedContainer::id);
    }

    auto find_container(uint16_t x_id) const
    {
        return std::ranges::lower_bound(m_vec, x_id, {}, &IndexedContainer::id);
    }
};