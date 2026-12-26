#include "bitmap.hpp"

Bitmap::Bitmap()
    : cardinality_{0}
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
