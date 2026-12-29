# Manual KSUID burn tests

Run these checks from the repository root before a release or after changing the
codec or generators. Neither command is part of pytest, the build, or CI.

## Python and Go interoperability

Use a Python environment with the normal CyKSUID build dependencies and Go 1.20+
on `PATH`. The first run downloads the pinned [Segment KSUID](https://github.com/segmentio/ksuid/tree/d33724947fcfba7949906c2b1821e96a1c8d06e7)
module. The Go binary is built in a temporary directory.

```sh
make build
PYTHONFAULTHANDLER=1 PYTHONMALLOC=debug python tools/burn/run.py > build/burn.json
```

Progress goes to stderr. A successful run exits zero and writes a JSON report
to stdout. Run without `-O`: the runner uses assertions. Allow several hundred
MB of memory for the uniqueness checks.

- Compare one million deterministic 20-byte inputs in both directions, including
  powers of 2 and 62 and their neighbors. Check one million random Base62 strings
  for matching decoded bytes, timestamps and overflow rejection.
- Cross-check 100,000 Go-generated IDs and 250,000 IDs from each Python generator.
  Compare each ID with its own serialized form, not with another random ID.
- Check 600,000 round trips across the three timestamp layouts and two million
  payloads from eight threads sharing one `FastGenerator`.
- Fuzz two million arbitrary byte strings and run 2.5 million more round trips.

The mutation sweep substitutes every byte at every position of four strings.
`mutations.non_base62` reports known differences on invalid characters separately.
For those inputs, the runner checks CyKSUID against the result digest from
`d4a1432`, not against Go's interpretation of invalid digits. A mismatch on a
valid KSUID always fails the run.

## Native codec sanitizers (optional)

Requires Bash, a C++ compiler with AddressSanitizer and UndefinedBehaviorSanitizer,
and a checkout containing commit `d4a1432` (before the encoder rewrite).

```sh
bash tools/burn/native/run.sh
```

This compares one million encodings and mutated decodes against that revision,
checks round trips and exits nonzero on a mismatch or sanitizer failure. Set
`CXX` to override the default `clang++` compiler.
