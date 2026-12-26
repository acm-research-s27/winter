#include "bitmap.hpp"

Bitmap::Bitmap()
    : cardinality_{0}
{
}

Bitmap::Bitmap(const std::bitset<MAX_SIZE>& set, size_t card)
    : bits_{set},
      cardinality_{card}
{
}

void Bitmap::insert(uint16_t x)
{
    if (!bits_[x])
    {
        ++cardinality_;
        bits_[x] = 1;
    }
}

void Bitmap::remove(uint16_t x)
{
    if (bits_[x])
    {
        --cardinality_;
        bits_[x] = 0;
    }
}

bool Bitmap::contains(uint16_t x) const
{
    return bits_[x];
}

size_t Bitmap::cardinality() const
{
    return cardinality_;
}

size_t Bitmap::size() const
{
    return bits_.size();
}

Bitmap operator|(const Bitmap& l, const Bitmap& r)
{
    const auto& result = l.bits() | r.bits();
    return Bitmap{result, result.count()};
}
