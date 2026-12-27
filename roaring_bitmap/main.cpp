#include <print>
#include "roaring_bitmap.hpp"

int main()
{
    roaring::RoaringBitmap map1;
    map1.insert(1);
    map1.insert(100000);

    roaring::RoaringBitmap map2;
    map2.insert(42);

    const auto both = map1 | map2;

    std::println("Does both contain 42: {}", both.contains(42));
    std::println("Does both contain 7: {}", both.contains(7));

    return 0;
}