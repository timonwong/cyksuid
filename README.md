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

### Optional batch generation

By default, CyKSUID requests fresh random bytes from `os.urandom` for each ID.
For high-volume generation of standard KSUIDs, reuse a `FastGenerator`:

```python
from cyksuid.v2 import FastGenerator

generate = FastGenerator()
ids = [generate() for _ in range(1000)]
```

Each generator reads 256 random bytes at a time, enough for 16 IDs. It
discards unused bytes when the PID changes after a fork. If you restore a
process snapshot with the same PID, create a new generator before use to
avoid reusing random bytes across instances.

## Benchmark

### Python implementations

Apple M3 Max, macOS arm64, CPython 3.12.14, Cython 3.0.10. Lower is better.

Median time in **milliseconds per 100,000 IDs**, normalized from seven samples
of about 300 ms each.

| Implementation | Generate (ms) | Generate Base62 (ms) | Parse (ms) | Encode (ms) | Round trip (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| CyKSUID (default) | 115 | 124 | 6 | 4 | 131 |
| CyKSUID (FastGenerator) | 14 | 19 | 6 | 4 | 26 |
| [ksuid-python 2.0.0](https://pypi.org/project/ksuid-python/2.0.0/) | 127 | 296 | 181 | 169 | 491 |
| [ksuid 1.3](https://pypi.org/project/ksuid/1.3/) | 141 | — | — | — | — |
| [pyksuid 1.3](https://pypi.org/project/pyksuid/1.3/) | 145 | 368 | 757 | 210 | 1,105 |
| [svix-ksuid 0.7.0](https://pypi.org/project/svix-ksuid/0.7.0/) | 157 | 896 | 777 | 745 | 1,715 |

- **Generate:** Create a new KSUID.
- **Generate Base62:** Create a new KSUID and encode it as Base62 text.
- **Parse:** Convert an existing Base62 string into a KSUID.
- **Encode:** Convert an existing KSUID into Base62 text.
- **Round trip:** Create, encode, and parse a KSUID.

Both CyKSUID rows share the same parser and encoder. Only `FastGenerator`
batches random bytes. The PyPI release of `ksuid` 1.3 supports hex only.
The shared Base62 input needs no padding, which `pyksuid` omits.

After `uv sync` (or `make build`), run the following with Python 3.10+ and
[uv](https://docs.astral.sh/uv/) installed. The four external packages all
import as `ksuid`, so each runs in an isolated environment. The CSV includes
batch sizes, raw sample times in milliseconds, and normalized medians.

```sh
uv run python tools/compare.py > build/compare.csv
```
