#pragma once

#include <memory>
#include <variant>

#include "array_container.hpp"
#include "bitmap.hpp"

class AdaptingContainer
{
    // start as vector container since empty containers are considered "sparse"
    using Variant = std::variant<ArrayContainer, std::unique_ptr<Bitmap>>;

   public:
    AdaptingContainer(uint16_t x);
    void alternate_container();
    void insert(uint16_t x);
    void remove(uint16_t x);
    bool contains(uint16_t x) const;
    size_t cardinality() const;
    bool empty() const;
    bool is_dense() const;

   private:
    Variant m_container;
};
