#pragma once

#include <cstdint>
#include <vector>

class ArrayContainer
{
   public:
    void insert(uint16_t x);

    void remove(uint16_t x);

    bool contains(uint16_t x) const;

    size_t cardinality() const;

    void reserve(size_t n);

    uint16_t operator[](size_t i)
    {
        return m_vec[i];
    }

    uint16_t operator[](size_t i) const
    {
        return m_vec[i];
    }

    // deduced return types must stay in the header to be usable from other files
    auto begin() const
    {
        return m_vec.begin();
    }
    auto end() const
    {
        return m_vec.end();
    }

   private:
    std::vector<uint16_t> m_vec;
};
