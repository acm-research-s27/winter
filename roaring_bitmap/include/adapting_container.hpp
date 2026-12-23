#pragma once

#include <variant>
#include <memory>

#include "array_container.hpp"
#include "bitmap.hpp"

class AdaptingContainer {
// start as vector container since empty containers are considered "sparse"
using Variant = std::variant<ArrayContainer, std::unique_ptr<Bitmap>>;
public:
    void alternate_container();

private:
    Variant m_container;
};
