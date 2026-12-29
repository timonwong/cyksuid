#include <stdint.h>

#include "cbase62.h"

// Error Codes
#define ERR_B62_INSUFFICIENT_OUTPUT_BUFFER -1
#define ERR_B62_INSUFFICIENT_INPUT_BUFFER -2
#define ERR_B62_INVALID_INPUT -3

#define _BASE62_BYTE_SIZE 20
#define _BASE62_ENCODED_SIZE 27

static constexpr char table_b2a_base62[] =
    "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz";
static constexpr unsigned char table_a2b_base62[] = {
    /* clang-format off */
    0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff,
    0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff,
    0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff,
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff,
    0xff, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24,
    25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 0xff, 0xff, 0xff, 0xff, 0xff,
    0xff, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50,
    51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 0xff, 0xff, 0xff, 0xff, 0xff,
    /* clang-format on */
};

// Even five legacy 0xff digits total at most 3,829,735,605, which fits in uint32_t.
static constexpr uint64_t chunk_base = 62 * 62 * 62 * 62 * 62;

int ksuid_b62_encode(char* dst, size_t dst_size, const unsigned char* src, size_t src_size) {
  if (src_size != _BASE62_BYTE_SIZE) {
    return ERR_B62_INSUFFICIENT_INPUT_BUFFER;
  }

  if (dst_size != _BASE62_ENCODED_SIZE) {
    return ERR_B62_INSUFFICIENT_OUTPUT_BUFFER;
  }

  const uint32_t parts[5] = {
      /* clang-format off */
      (uint32_t)(src[0]) << 24 | (uint32_t)(src[1]) << 16 | (uint32_t)(src[2]) << 8 | (uint32_t)(src[3]),
      (uint32_t)(src[4]) << 24 | (uint32_t)(src[5]) << 16 | (uint32_t)(src[6]) << 8 | (uint32_t)(src[7]),
      (uint32_t)(src[8]) << 24 | (uint32_t)(src[9]) << 16 | (uint32_t)(src[10]) << 8 | (uint32_t)(src[11]),
      (uint32_t)(src[12]) << 24 | (uint32_t)(src[13]) << 16 | (uint32_t)(src[14]) << 8 | (uint32_t)(src[15]),
      (uint32_t)(src[16]) << 24 | (uint32_t)(src[17]) << 16 | (uint32_t)(src[18]) << 8 | (uint32_t)(src[19]),
      /* clang-format on */
  };

  // Expand each word's place value in base 62^5 once, rather than repeatedly
  // dividing a 160-bit quotient. Row j, column i = (2^(32*(4-i)) / chunk_base^j) % chunk_base.
  // Every row sums to < 2^31, so the dot product plus carry fits in uint64_t.
  static constexpr uint64_t weights[5][5] = {
      {107176928, 117170144, 91108768, 630435968, 1},
      {144698879, 286839007, 896657517, 4, 0},
      {80953756, 36295636, 21, 0, 0},
      {59632986, 103, 0, 0, 0},
      {483, 0, 0, 0, 0},
  };

  uint64_t carry = 0;
  size_t end = _BASE62_ENCODED_SIZE;
  for (const auto& row : weights) {
    for (size_t i = 0; i < 5; ++i) {
      carry += parts[i] * row[i];
    }
    uint32_t digits = static_cast<uint32_t>(carry % chunk_base);
    carry /= chunk_base;
    for (size_t i = 1; i <= 5; ++i) {
      dst[end - i] = table_b2a_base62[digits % 62];
      digits /= 62;
    }
    end -= 5;
  }
  // After 25 digits the quotient is less than 62^2, including leading zeros.
  dst[0] = table_b2a_base62[carry / 62];
  dst[1] = table_b2a_base62[carry % 62];

  return 0;
}

int ksuid_b62_decode(unsigned char* dst, size_t dst_size, const char* src, size_t src_size) {
  if (src_size != _BASE62_ENCODED_SIZE) {
    return ERR_B62_INSUFFICIENT_INPUT_BUFFER;
  }

  if (dst_size != _BASE62_BYTE_SIZE) {
    return ERR_B62_INSUFFICIENT_OUTPUT_BUFFER;
  }

  uint8_t digits[_BASE62_ENCODED_SIZE];
  for (size_t i = 0; i < _BASE62_ENCODED_SIZE; ++i) {
    const uint8_t c = src[i];
    if (c >= 0x80) {
      return ERR_B62_INVALID_INPUT;
    }
    // Preserve the original 0xff digit for non-alphanumeric ASCII.
    digits[i] = table_a2b_base62[c];
  }

  uint32_t parts[5] = {digits[0] * 62u + digits[1]};
  for (size_t pos = 2; pos < _BASE62_ENCODED_SIZE; pos += 5) {
    uint32_t chunk = 0;
    for (size_t i = 0; i < 5; ++i) {
      chunk = chunk * 62 + digits[pos + i];
    }
    uint64_t carry = chunk;
    for (auto& word : parts) {
      const uint64_t value = word * chunk_base + carry;
      word = static_cast<uint32_t>(value);
      carry = value >> 32;
    }
    if (carry) {
      return ERR_B62_INSUFFICIENT_OUTPUT_BUFFER;
    }
  }

  for (auto word : parts) {
    dst[--dst_size] = static_cast<uint8_t>(word);
    dst[--dst_size] = static_cast<uint8_t>(word >> 8);
    dst[--dst_size] = static_cast<uint8_t>(word >> 16);
    dst[--dst_size] = static_cast<uint8_t>(word >> 24);
  }

  return 0;
}
