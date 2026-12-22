#include <stdint.h>
#define KYBER_Q 3329

// KyberSlash-shaped: source-level division by constant.
uint8_t poly_tomsg_byte(uint16_t t) {
    return (uint8_t)(((((uint32_t)t << 1) + KYBER_Q / 2) / KYBER_Q) & 1);
}

// Guaranteed runtime divide: divisor is not a constant.
uint8_t div_variable(uint16_t t, uint16_t q) {
    return (uint8_t)(t / q);
}
