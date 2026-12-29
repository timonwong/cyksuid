#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

# Keep the reference codec and its header together, independent of the current checkout.
baseline=d4a1432cf3261b5384478dd43a85414cd9f7cfd7
for file in cbase62.h cbase62.cc; do
  git show "$baseline:cyksuid/$file" > "$tmp/$file"
done

flags=(-std=c++11 -O2 -g "-fsanitize=address,undefined" -fno-sanitize-recover=all)
"${CXX:-clang++}" "${flags[@]}" -Dksuid_b62_encode=old_encode -Dksuid_b62_decode=old_decode \
  -c "$tmp/cbase62.cc" -o "$tmp/baseline.o"
"${CXX:-clang++}" "${flags[@]}" -Icyksuid tools/burn/native/compare.cc \
  cyksuid/cbase62.cc "$tmp/baseline.o" -o "$tmp/compare"
"$tmp/compare"
