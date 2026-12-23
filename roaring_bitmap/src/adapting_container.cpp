#include "adapting_container.hpp"

void AdaptingContainer::alternate_container() {
    // smartly alternate so check current variant
    // don't place limitations in the function, let user decide when the right time to switch is
    

    // case 1: sparse -> dense
    if (std::holds_alternative<ArrayContainer>(m_container)) {
        auto p_bits = std::make_unique<Bitmap>();
        const auto& array_ref = std::get<ArrayContainer>(m_container);
        for (const auto x : array_ref) {
            // transfer to bitmap
            p_bits->insert(x);
        }

        // switch variant container
        m_container = std::move(p_bits);
    }
    // case 2: dense -> sparse
    else {
        // transfer data
        const auto& ref_to_p_bitset = std::get<std::unique_ptr<Bitmap>>(m_container);

        ArrayContainer arr_container;
        arr_container.reserve(ref_to_p_bitset->cardinality());

        for (auto i{0zu}; i < ref_to_p_bitset->size(); ++i) {
            if (ref_to_p_bitset->contains(i)) {
                arr_container.insert(i);
            }
        }
        
        // switch variant container
        m_container = std::move(arr_container);
    }
}
