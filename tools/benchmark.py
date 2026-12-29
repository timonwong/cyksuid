"""Run with PYTHONPATH=. python tools/benchmark.py after `make build`."""

from timeit import Timer

from cyksuid import v2
from cyksuid.v2 import ksuid, parse

text = "Afwp2wWXH1RpvLDMXQkmZtUlWzr"
uid = parse(text)

# Keep batch sizes fixed across builds, targeting hundreds of milliseconds per sample.
cases = [
    ("ksuid()", 400_000),
    ("str(ksuid())", 400_000),
    ("parse(text)", 3_000_000),
    ("str(uid)", 1_800_000),
    ("parse(str(ksuid()))", 400_000),
]
if hasattr(v2, "FastGenerator"):
    fast = v2.FastGenerator()
    cases.extend([
        ("fast()", 400_000),
        ("str(fast())", 400_000),
        ("parse(str(fast()))", 400_000),
    ])

for operation, count in cases:
    timer = Timer(operation, globals=globals())
    timer.timeit(1_000)
    elapsed = timer.timeit(count)
    print(f"{operation:20} {count:9,d} {elapsed * 1000:4.0f} ms")
