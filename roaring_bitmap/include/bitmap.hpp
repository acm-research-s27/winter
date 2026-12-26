#pragma once

#include <bitset>
#include <cstddef>
#include <cstdint>

namespace roaring
{
class Bitmap
{
    static constexpr size_t MAX_SIZE = 65536;

   public:
    Bitmap();
    Bitmap(const std::bitset<MAX_SIZE>& set, size_t card);

    void insert(uint16_t x);

    void remove(uint16_t x);

    bool contains(uint16_t x) const;

    size_t cardinality() const;

    size_t size() const;

    const std::bitset<MAX_SIZE>& bits() const
    {
        return m_bits;
    }

    friend Bitmap operator|(const Bitmap& l, const Bitmap& r);

   private:
    std::bitset<MAX_SIZE> m_bits;
    size_t m_cardinality;
};
} // namespace roaring
