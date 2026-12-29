#include <cassert>
#include <cstdio>
#include <cstring>
#include <random>

#include "cbase62.h"

extern "C" int old_encode(char*, size_t, const unsigned char*, size_t);
extern "C" int old_decode(unsigned char*, size_t, const char*, size_t);

int main() {
  std::mt19937 rng(17);
  unsigned char raw[20], decoded[20], previous[20];
  char expected[27], text[27];
  for (int i = 0; i < 1000000; ++i) {
    for (auto& byte : raw) {
      byte = static_cast<unsigned char>(rng());
    }
    if (i <= 20) {
      std::memset(raw, 0, i);
    } else if (i == 21) {
      std::memset(raw, 255, sizeof(raw));
    }

    assert(old_encode(expected, sizeof(expected), raw, sizeof(raw)) == 0);
    assert(ksuid_b62_encode(text, sizeof(text), raw, sizeof(raw)) == 0);
    assert(std::memcmp(expected, text, sizeof(text)) == 0);
    assert(ksuid_b62_decode(decoded, sizeof(decoded), text, sizeof(text)) == 0);
    assert(std::memcmp(raw, decoded, sizeof(raw)) == 0);

    text[rng() % sizeof(text)] = static_cast<char>(rng());
    const int status = old_decode(previous, sizeof(previous), text, sizeof(text));
    assert(ksuid_b62_decode(decoded, sizeof(decoded), text, sizeof(text)) == status);
    if (status == 0) {
      assert(std::memcmp(previous, decoded, sizeof(decoded)) == 0);
    }
  }
  std::puts("1,000,000 encodings, round trips and mutated decodes matched");
}
