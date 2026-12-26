#include "roaring_bitmap.hpp"

#include <utility>

namespace roaring
{
namespace
{
std::pair<uint16_t, uint16_t> decompose(uint32_t big_x)
{
    return std::make_pair(big_x >> 16, big_x & 0xFFFF);
}
} // namespace

void RoaringBitmap::insert(uint32_t big_x)
{
    // take the first 16 as the id
    // take the second 16 as the content

    auto [x_id, x_val] = decompose(big_x);
    auto it = find_container(x_id);

    if (it == m_vec.end() || it->id != x_id)
    {
        m_vec.emplace(it, IndexedContainer{AdaptingContainer{x_val}, x_id});
    }
    else
    {
        it->container.insert(x_val);
    }
}

void RoaringBitmap::remove(uint32_t big_x)
{
    auto [x_id, x_val] = decompose(big_x);
    auto it = find_container(x_id);

    if (it == m_vec.end() || it->id != x_id)
    {
        return;
    }

    it->container.remove(x_val);

    if (it->container.empty())
    {
        m_vec.erase(it);
    }
}

bool RoaringBitmap::contains(uint32_t big_x) const
{
    auto [x_id, x_val] = decompose(big_x);
    auto it = find_container(x_id);

    if (it == m_vec.end() || it->id != x_id)
    {
        return false;
    }

    return it->container.contains(x_val);
}

size_t RoaringBitmap::container_count() const
{
    return m_vec.size();
}

void RoaringBitmap::insert_container(IndexedContainer container)
{
    auto it = find_container(container.id);
    m_vec.insert(it, std::move(container));
}

RoaringBitmap::IndexedContainer operator|(const RoaringBitmap::IndexedContainer& l,
                                          const RoaringBitmap::IndexedContainer& r)
{
    return RoaringBitmap::IndexedContainer{l.container | r.container, l.id};
}

RoaringBitmap operator|(const RoaringBitmap& l_map, const RoaringBitmap& r_map)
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
            result_map.insert_container(RoaringBitmap::IndexedContainer{container.container.clone(), container.id});
        }
        else if (l_idx == l_n || r_map[r_idx].id < l_map[l_idx].id)
        {
            const auto& container = r_map[r_idx++];
            result_map.insert_container(RoaringBitmap::IndexedContainer{container.container.clone(), container.id});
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
} // namespace roaring
