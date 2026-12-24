#include "roaring_bitmap.hpp"
#include <algorithm>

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

// make static later
std::pair<uint16_t, uint16_t> RoaringBitmap::decompose(uint32_t big_x) const
{
    return std::make_pair(big_x >> 16, big_x & 0xFFFF);
}
