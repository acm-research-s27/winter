#include "array_container.hpp"

#include <algorithm>

namespace roaring
{
void ArrayContainer::insert(uint16_t x)
{
    auto it = std::lower_bound(m_vec.begin(), m_vec.end(), x);

    if (it != m_vec.end() && *it == x)
    {
        return;
    }

    m_vec.insert(it, x);
}

void ArrayContainer::remove(uint16_t x)
{
    auto it = std::lower_bound(m_vec.begin(), m_vec.end(), x);

    if (it != m_vec.end() && *it == x)
    {
        m_vec.erase(it);
    }
}

bool ArrayContainer::contains(uint16_t x) const
{
    return std::binary_search(m_vec.begin(), m_vec.end(), x);
}

size_t ArrayContainer::cardinality() const
{
    return m_vec.size(); // no dupes, so should automatically be cardinality otherwise contract violation
}

void ArrayContainer::reserve(size_t n)
{
    m_vec.reserve(n);
}
} // namespace roaring
