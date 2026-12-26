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
    AdaptingContainer() = default;
    AdaptingContainer(uint16_t x);
    void alternate_container();
    void insert(uint16_t x);
    void remove(uint16_t x);
    bool contains(uint16_t x) const;
    size_t cardinality() const;
    bool empty() const;
    bool is_dense() const;

    AdaptingContainer clone() const
    {
        AdaptingContainer result;
        if (is_dense())
        {
            result.m_container = std::make_unique<Bitmap>(*std::get<std::unique_ptr<Bitmap>>(m_container));
        }
        else
        {
            result.m_container = std::get<ArrayContainer>(m_container);
        }
        return result;
    }

    static ArrayContainer merge_algorithm(const ArrayContainer& arr1, const ArrayContainer& arr2)
    {
        ArrayContainer res;

        size_t l{0};
        size_t r{0};
        size_t l_n = arr1.cardinality();
        size_t r_n = arr2.cardinality();

        while (l < l_n || r < r_n)
        {
            if (l == l_n)
            {
                res.insert(arr2[r++]);
            }
            else if (r == r_n)
            {
                res.insert(arr1[l++]);
            }
            else if (arr1[l] < arr2[r])
            {
                res.insert(arr1[l++]);
            }
            else if (arr2[r] < arr1[l])
            {
                res.insert(arr2[r++]);
            }
            else
            {
                res.insert(arr1[l]);
                ++l;
                ++r;
            }
        }

        return res;
    }

    static Bitmap arrays_to_map(const ArrayContainer& arr1, const ArrayContainer& arr2)
    {
        Bitmap res;

        size_t l{0};
        size_t r{0};
        size_t l_n = arr1.cardinality();
        size_t r_n = arr2.cardinality();

        while (l < l_n || r < r_n)
        {
            if (l == l_n)
            {
                res.insert(arr2[r++]);
            }
            else if (r == r_n)
            {
                res.insert(arr1[l++]);
            }
            else if (arr1[l] < arr2[r])
            {
                res.insert(arr1[l++]);
            }
            else if (arr2[r] < arr1[l])
            {
                res.insert(arr2[r++]);
            }
            else
            {
                res.insert(arr1[l]);
                ++l;
                ++r;
            }
        }

        return res;
    }
    
    static ArrayContainer map_to_array(const Bitmap& map)
    {
        ArrayContainer res;
        for (auto i{0zu}; i < map.size(); ++i)
        {
            if (map.contains(i))
            {
                res.insert(i);
            }
        }

        return res;
    }
    
    friend AdaptingContainer operator|(const AdaptingContainer& l, const AdaptingContainer& r)
    {
        using pBitmap = std::unique_ptr<Bitmap>;

        AdaptingContainer adapting_container;
        bool left_is_bitmap = std::holds_alternative<pBitmap>(l.m_container);
        bool right_is_bitmap = std::holds_alternative<pBitmap>(r.m_container);

        if (left_is_bitmap and right_is_bitmap)
        {
            const auto& l_map = *std::get<pBitmap>(l.m_container);
            const auto& r_map = *std::get<pBitmap>(r.m_container);

            adapting_container.m_container = std::make_unique<Bitmap>(l_map | r_map);
        }
        else if (left_is_bitmap != right_is_bitmap)
        {
            const ArrayContainer* p_array;
            const Bitmap* p_bitmap;
            if (!left_is_bitmap)
            {
                p_array = &std::get<ArrayContainer>(l.m_container);
                p_bitmap = std::get<pBitmap>(r.m_container).get();
            }
            else
            {
                p_array = &std::get<ArrayContainer>(r.m_container);
                p_bitmap = std::get<pBitmap>(l.m_container).get();
            }

            auto the_container = std::make_unique<Bitmap>(*p_bitmap);
            for (uint16_t value : *p_array)
            {
                the_container->insert(value);
            }

            adapting_container.m_container = std::move(the_container);
        }
        else
        {
            // last algo, array vs. array
            const auto& arr1 = std::get<ArrayContainer>(l.m_container);
            const auto& arr2 = std::get<ArrayContainer>(r.m_container);

            if (arr1.cardinality() + arr2.cardinality() <= 4096)
            {
                ArrayContainer arr = merge_algorithm(arr1, arr2);
                adapting_container.m_container = arr;
            }
            else
            {
                ArrayContainer array_container;
                Bitmap b_map = arrays_to_map(arr1, arr2);

                if (b_map.cardinality() <= 4096)
                {
                    array_container = map_to_array(b_map);
                    adapting_container.m_container = std::move(array_container);
                }
                else
                {
                    adapting_container.m_container = std::make_unique<Bitmap>(b_map);
                }
            }
        }

        return adapting_container;
    }

   private:
    Variant m_container;
};
