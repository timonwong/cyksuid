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

Median time per fixed batch using the v2 API (lower is better). Measurements
come from 10 paired runs on macOS arm64 with CPython 3.12.14 and Cython 3.0.10,
alternating which build ran first.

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
built checkout in turn. For a comparison with `svix-ksuid`, run `make bench`.
