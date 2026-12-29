# CyKSUID

A high performance Cython implementation of
[KSUID](https://github.com/segmentio/ksuid) (K-Sortable Globally Unique
IDs).

## Badges

![Build Status](https://github.com/timonwong/cyksuid/workflows/Test/badge.svg)
[![Coverage](https://img.shields.io/codecov/c/github/timonwong/cyksuid?token=Nutf41gwoG)](https://app.codecov.io/gh/timonwong/cyksuid)
[![License](https://img.shields.io/github/license/timonwong/cyksuid.svg)](/LICENSE)
[![Release](https://img.shields.io/github/release/timonwong/cyksuid.svg)](https://github.com/timonwong/cyksuid/releases/latest)

## LICENSE

New BSD. See [License
File](https://github.com/timonwong/cyksuid/blob/master/LICENSE).

## Install

`cyksuid` is on the Python Package Index
([PyPI](https://pypi.org/project/cyksuid)):

```bash
pip install cyksuid
```

## Dependencies

`cyksuid` supports Python 3.7+ with a common codebase. It is developed
in Cython, but requires no dependency other than CPython and a C
compiler.

## Sample Usage

### v1 API

```python
from cyksuid import ksuid, parse

uid = ksuid.ksuid()

uid.bytes       # b'\x0f\xd4oB\x81I\xe5\x8d\x95\xb5\xeb\xbc"\xa0\xcd\xfe)N\xe0I'
uid.hex         # '0fd46f428149e58d95b5ebbc22a0cdfe294ee049'
uid.datetime    # datetime.datetime(2022, 10, 12, 13, 12, 34)
uid.timestamp   # 1665580354
uid.encoded     # b'2G2IfS6177qFICE3w10eMjgYu89'

parse(uid.encoded)
```

### v2 API

```python
from cyksuid.v2 import ksuid, parse

uid = ksuid()

uid.bytes       # b'\x0f\xd4oB\x81I\xe5\x8d\x95\xb5\xeb\xbc"\xa0\xcd\xfe)N\xe0I'
uid.hex         # '0fd46f428149e58d95b5ebbc22a0cdfe294ee049'
uid.datetime    # datetime.datetime(2022, 10, 12, 13, 12, 34, tzinfo=datetime.timezone.utc)
uid.timestamp   # 1665580354.0
uid.encoded     # b'2G2IfS6177qFICE3w10eMjgYu89'
str(uid)        # '2G2IfS6177qFICE3w10eMjgYu89'

parse(uid.encoded)
```

### Random payloads

By default, CyKSUID reads up to 256 bytes at a time from `os.urandom` and
uses each slice once. A PID change discards unused bytes. If your deployment
clones running processes without changing their PID, pass `rand_func=os.urandom`
to `ksuid()` to request fresh bytes for every ID.

## Benchmark

Results below are from an Apple M3 Max running macOS arm64, CPython 3.12.14
and Cython 3.0.10. Lower times are better.

### CyKSUID v2 across builds

Median time per fixed batch over 10 paired runs, alternating which build ran first.

| Operation | IDs per batch | [Baseline `d51ff97`](https://github.com/timonwong/cyksuid/commit/d51ff9712487167d95e889f8be85b47a5ab4e8df) | Optimized | Speedup |
| --- | ---: | ---: | ---: | ---: |
| Generate: `ksuid()` | 500,000 | 572 ms | 101 ms | 5.66× |
| Parse: `parse(text)` | 3,000,000 | 453 ms | 188 ms | 2.41× |
| Encode: `uid.encoded` | 2,500,000 | 530 ms | 163 ms | 3.25× |
| Round trip: `parse(str(ksuid()))` | 400,000 | 627 ms | 155 ms | 4.06× |

Times are rounded to whole milliseconds after computing speedups. Parsing
and encoding reuse a fixed input; each round trip generates a new ID.

To run one sample of each batch from the repository root:

```sh
make build
PYTHONPATH=. python tools/benchmark.py
```

To compare builds, run the same script with `PYTHONPATH` pointing to each
built checkout in turn.

### Python implementations

Median time in **milliseconds per 100,000 IDs**, normalized from seven samples
of about 300 ms each. Each library uses its default generator. Parsing and
encoding use the same 27-character Base62 string and corresponding 20-byte ID.
Here, encoding returns a Python `str`, not the `bytes` measured above.
A round trip generates a fresh ID, encodes it to text, and parses it back.

| Implementation | Generate | Parse | Encode | Round trip |
| --- | ---: | ---: | ---: | ---: |
| CyKSUID v2 | 20 | 6 | 12 | 41 |
| [ksuid-python 2.0.0](https://pypi.org/project/ksuid-python/2.0.0/) | 133 | 192 | 173 | 516 |
| [ksuid 1.3](https://pypi.org/project/ksuid/1.3/) | 150 | — | — | — |
| [pyksuid 1.3](https://pypi.org/project/pyksuid/1.3/) | 155 | 799 | 219 | 1,190 |
| [svix-ksuid 0.7.0](https://pypi.org/project/svix-ksuid/0.7.0/) | 164 | 787 | 754 | 1,781 |

- With a separate `os.urandom` call per ID (`ksuid(rand_func=os.urandom)`),
  CyKSUID generation took **129 ms** per 100,000 IDs instead of 20 ms.
- The `ksuid` 1.3 release on PyPI only formats IDs as hex. `pyksuid` uses
  `toBase62()` and `fromBase62()` and does not pad leading zeros. The shared
  input needs no padding.

After `make build`, run the following with Python 3.10+ and
[uv](https://docs.astral.sh/uv/) installed. The four external packages all
import as `ksuid`, so each runs in an isolated environment. The CSV includes
batch sizes, raw sample times in milliseconds, and normalized medians.

```sh
python tools/compare.py > build/compare.csv
```
