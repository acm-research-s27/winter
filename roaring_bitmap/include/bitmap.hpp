#pragma once

#include <bitset>
#include <cstdint>

class Bitmap {
public:
    Bitmap();

    void insert(uint16_t x);

    void remove(uint16_t x);

    bool contains(uint16_t x) const;

    size_t cardinality() const;

    size_t size() const;

private:
    static constexpr size_t MAX_SIZE = 65536;
    std::bitset<MAX_SIZE> bits_;
    size_t cardinality_;
};
