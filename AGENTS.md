# CyKSUID

Cython + C++ implementation of [KSUID](https://github.com/segmentio/ksuid).
Core extensions live in `cyksuid/_ksuid.pyx` (KSUID types and `FastGenerator`) and `cyksuid/fast_base62.pyx` + `cyksuid/cbase62.cc` (Base62 codec). Public Python entry points are `cyksuid/v2.py` (primary) and `cyksuid/ksuid.py` (v1 compatibility layer).

## Development (`uv`)

Use `uv` for all local environment, build, and test workflows:

- `uv sync` — create `.venv`, install dev tools, and build Cython extensions in-place (`editable_mode = "compat"` places `.so` files inside `cyksuid/`).
- `uv run pytest -v` — run the test suite; `[tool.uv] cache-keys` automatically rebuilds extensions when `.pyx`, `.pxd`, `.h`, `.cc`, `setup.py`, `pyproject.toml`, or `CYKSUID_DEBUG` changes.
- `CYKSUID_DEBUG=1 uv run pytest -v --cov` (or `make coverage`) — debug build with Cython line tracing (`CYTHON_TRACE`) and coverage XML; keep `CYKSUID_DEBUG=1` on the `uv run` command so `uv` does not rebuild without debug.
- `uv run mypy cyksuid` — type-check public modules and `.pyi` stubs.

Generated `cyksuid/*.cpp` files are gitignored; `setup.py` compiles from `.pyx` automatically when `.cpp` files are absent, and from pre-generated `.cpp` files in sdists unless `--with-cython` / `WITH_CYTHON=1` is passed.

## Invariants

- **v1 vs v2 API semantics**: `cyksuid.ksuid.KSUID` returns a naive UTC `datetime` and `int` `timestamp`; `cyksuid.v2.Ksuid` returns a timezone-aware UTC `datetime` and `float` `timestamp`. Preserve both contracts.
- **Type stubs**: update `cyksuid/_ksuid.pyi` and `cyksuid/fast_base62.pyi` whenever exported Cython signatures change.
- **Legacy invalid-Base62 decode**: invalid-character decode behavior is intentionally pinned to commit `d4a1432` for backward compatibility; valid KSUIDs must match Segment's Go reference implementation.
- **Commits & versioning**: use Conventional Commits. `perf:` commits bump the minor version via custom release-please logic while staying under "Performance Improvements" in the changelog.

## References (load on demand)

- **Codec or generator changes, or pre-release stress testing** → read [`tools/burn/README.md`](tools/burn/README.md) (Go Segment KSUID interop burn test and native ASan/UBSan sanitizer sweep).
- **Performance benchmarking or cross-library comparison** → read [`tools/benchmark.py`](tools/benchmark.py) and [`tools/compare.py`](tools/compare.py) (run via `make bench` or `uv run python tools/compare.py`).
- **C/C++ formatting or static analysis** → follow [`.clang-format`](.clang-format) and [`.clang-tidy`](.clang-tidy).
- **Cython/C++ compiler flags or wheel build matrix** → read [`setup.py`](setup.py) and `[tool.cibuildwheel]` in [`pyproject.toml`](pyproject.toml).
- **Release automation, version bumps, or sdist/wheel publishing** → read [`release-please-config.json`](release-please-config.json), [`.github/release-please/release-pr.cjs`](.github/release-please/release-pr.cjs), and [`.github/workflows/wheels.yml`](.github/workflows/wheels.yml).
