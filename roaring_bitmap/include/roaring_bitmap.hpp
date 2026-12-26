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

    IndexedContainer& operator[](size_t idx)
    {
        return m_vec[idx];
    }

    const IndexedContainer& operator[](size_t idx) const
    {
        return m_vec[idx];
    }

    friend IndexedContainer operator|(const IndexedContainer& l, const IndexedContainer& r)
    {
        return IndexedContainer{l.container | r.container, l.id};
    }

    void insert_container(IndexedContainer container)
    {
        auto it = find_container(container.id);
        m_vec.insert(it, std::move(container));
    }

    friend RoaringBitmap operator|(const RoaringBitmap& l_map, const RoaringBitmap& r_map)
    {
        RoaringBitmap result_map;
        size_t l_idx{0};
        size_t r_idx{0};
        auto l_n = l_map.container_count();
        auto r_n = r_map.container_count();

        while (l_idx < l_n || r_idx < r_n)
        {
            if (r_idx == r_n || (l_idx < l_n && l_map[l_idx].id < r_map[r_idx].id))
            {
                const auto& container = l_map[l_idx++];
                result_map.insert_container(IndexedContainer{container.container.clone(), container.id});
            }
            else if (l_idx == l_n || r_map[r_idx].id < l_map[l_idx].id)
            {
                const auto& container = r_map[r_idx++];
                result_map.insert_container(IndexedContainer{container.container.clone(), container.id});
            }
            else
            {
                result_map.insert_container(l_map[l_idx] | r_map[r_idx]);
                ++l_idx;
                ++r_idx;
            }
        }

        return result_map;
    }
};
