#include "bitmap.hpp"

namespace roaring
{
Bitmap::Bitmap()
    : m_cardinality{0}
{
}

Bitmap::Bitmap(const std::bitset<MAX_SIZE>& set, size_t card)
    : m_bits{set},
      m_cardinality{card}
{
}

void Bitmap::insert(uint16_t x)
{
    if (!m_bits[x])
    {
        ++m_cardinality;
        m_bits[x] = 1;
    }
}

void Bitmap::remove(uint16_t x)
{
    if (m_bits[x])
    {
        --m_cardinality;
        m_bits[x] = 0;
    }
}

bool Bitmap::contains(uint16_t x) const
{
    return m_bits[x];
}

size_t Bitmap::cardinality() const
{
    return m_cardinality;
}

size_t Bitmap::size() const
{
    return m_bits.size();
}

Bitmap operator|(const Bitmap& l, const Bitmap& r)
{
    const auto& result = l.bits() | r.bits();
    return Bitmap{result, result.count()};
}
} // namespace roaring
