"""Manual CyKSUID interoperability and stress checks. See README.md."""

import hashlib
import json
import os
import random
import struct
import subprocess
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from cyksuid.fast_base62 import fast_b62decode, fast_b62encode
from cyksuid.v2 import MAX_ENCODED, FastGenerator, Ksuid, Ksuid40, Ksuid48, ksuid, parse

ALPHABET = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
BATCH = 10_000
# A fixed-size protocol preserves NULs, newlines and non-ASCII bytes in fuzz inputs.
DECODED = struct.Struct(">?20sQ")
GENERATED = struct.Struct(">20s27s")


def oracle(binary, mode, data=b""):
    return subprocess.run(
        [binary, mode], input=data, stdout=subprocess.PIPE, check=True
    ).stdout


def vectors():
    values = {0, (1 << 160) - 1}
    for base, digits in ((2, 160), (62, 27)):
        for i in range(digits):
            values.update(base**i + delta for delta in (-1, 0, 1))
    for value in sorted(values):
        yield value.to_bytes(20, "big")
    for i in range(1_000_000 - len(values)):
        yield hashlib.blake2b(i.to_bytes(8, "big"), digest_size=20).digest()


def check_vectors(binary):
    source = vectors()
    for _ in range(100):
        rows = [next(source) for _ in range(BATCH)]
        texts = oracle(binary, "encode", b"".join(rows))
        assert len(texts) == 27 * len(rows)
        encoded = []
        for raw, (text,) in zip(rows, struct.iter_unpack("27s", texts)):
            own = fast_b62encode(raw)
            assert own == text, (raw.hex(), own, text)
            assert fast_b62decode(text) == parse(text).bytes == raw, text
            encoded.append(own)
        check_texts(binary, encoded, expected=rows)
    return 100 * BATCH


def decode(text):
    try:
        raw = fast_b62decode(text)
    except ValueError:
        raw = None
    try:
        parsed = parse(text).bytes
    except ValueError:
        parsed = None
    assert raw == parsed, (text, raw, parsed)
    return raw


def check_texts(binary, texts, expected=None, legacy=False):
    results = oracle(binary, "decode", b"".join(texts))
    assert len(results) == DECODED.size * len(texts)
    counts = Counter()
    for i, (ok, go_raw, timestamp) in enumerate(DECODED.iter_unpack(results)):
        text = texts[i]
        raw = decode(text)
        if legacy:
            # The two libraries historically assign different values to invalid digits.
            if ok and raw is not None:
                counts["same" if raw == go_raw else "different_bytes"] += 1
            elif ok or raw is not None:
                counts["go_only" if ok else "cyksuid_only"] += 1
            else:
                counts["both_reject"] += 1
            continue
        assert ok == (text <= MAX_ENCODED) == (raw is not None), text
        if expected is not None:
            assert ok and raw == expected[i], text
        if ok:
            assert raw == go_raw, (text, raw, go_raw)
            uid = parse(text.decode("ascii"))
            assert uid.timestamp == timestamp and uid.bytes == raw, text
            assert uid.encoded == str(uid).encode("ascii") == text, text
        counts["accepted" if ok else "overflow"] += 1
    return counts


def check_mutations(binary):
    seeds = [b"0" * 27, MAX_ENCODED, b"z" * 27, b"Afwp2wWXH1RpvLDMXQkmZtUlWzr"]
    mutations = [
        seed[:i] + bytes([b]) + seed[i + 1 :]
        for seed in seeds
        for i in range(27)
        for b in range(256)
    ]
    valid = [s for s in mutations if s.isalnum()]
    invalid = [s for s in mutations if not s.isalnum()]
    counts = check_texts(binary, invalid, legacy=True)
    # Freeze the pre-optimization CyKSUID results, not Go's non-standard inputs.
    digest = hashlib.sha256()
    for text in invalid:
        raw = decode(text)
        digest.update(b"\x00" if raw is None else b"\x01" + raw)
    assert (
        digest.hexdigest()
        == "a6585c065de51bb97477a7ff9aaec693bc52994ca109657889c8e7b8c4f4de2a"
    ), counts
    return {"base62": check_texts(binary, valid), "non_base62": counts}


def check_random_text(binary):
    rng = random.Random(1024)
    counts = Counter()
    for _ in range(100):
        texts = [bytes(rng.choices(ALPHABET, k=27)) for _ in range(BATCH)]
        counts.update(check_texts(binary, texts))
    return counts


def check_generated(binary, generate):
    seen = set()
    for _ in range(25):
        start = int(time.time())
        ids = [generate() for _ in range(BATCH)]
        end = int(time.time())
        for uid in ids:
            assert start <= uid.timestamp <= end
            assert uid.payload == uid.bytes[4:] and len(uid.payload) == 16
            assert uid.payload not in seen, "duplicate payload"
            seen.add(uid.payload)
        texts = [str(uid).encode("ascii") for uid in ids]
        check_texts(binary, texts, expected=[uid.bytes for uid in ids])
    return len(seen)


def check_go_generated(binary):
    records = oracle(binary, "generate")
    assert len(records) == 100_000 * GENERATED.size
    seen = set()
    for raw, text in GENERATED.iter_unpack(records):
        uid = parse(text)
        assert uid.bytes == fast_b62decode(text) == raw, text
        assert uid.encoded == text
        seen.add(raw)
    assert len(seen) == 100_000
    return len(seen)


def check_objects():
    for i in range(200_000):
        raw = hashlib.sha256(i.to_bytes(8, "big")).digest()[:20]
        expected = fast_b62encode(raw)
        for cls in (Ksuid, Ksuid40, Ksuid48):
            uid = cls(raw)
            assert uid.encoded == str(uid).encode("ascii") == expected
            assert parse(str(uid), ksuid_cls=cls).bytes == raw
    return 600_000


def check_threads():
    generate = FastGenerator()

    def batch(_):
        return [generate().payload for _ in range(250_000)]

    with ThreadPoolExecutor(max_workers=8) as pool:
        seen = {p for payloads in pool.map(batch, range(8)) for p in payloads}
    assert len(seen) == 2_000_000, "duplicate payload in shared FastGenerator"
    return len(seen)


def fuzz():
    rng = random.Random(42)
    rejected = 0
    for _ in range(2_000_000):
        text = rng.getrandbits(216).to_bytes(27, "big")
        raw = decode(text)
        if raw is None:
            rejected += 1
        else:
            assert fast_b62decode(fast_b62encode(raw)) == raw
    generate = FastGenerator()
    for _ in range(2_000_000):
        uid = generate()
        assert parse(str(uid)) == uid
    for _ in range(500_000):
        uid = Ksuid(os.urandom(20))
        assert parse(str(uid)) == uid
    return {"random_bytes": 2_000_000, "rejected": rejected, "round_trips": 2_500_000}


def main():
    if not __debug__:
        sys.exit("Run without -O or PYTHONOPTIMIZE; checks require assertions.")
    report = {"python": sys.version, "platform": sys.platform}
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / ("oracle.exe" if os.name == "nt" else "oracle")
        subprocess.run(
            ["go", "build", "-mod=readonly", "-o", binary, "."], cwd=HERE, check=True
        )
        for name, check in [
            ("vectors", lambda: check_vectors(binary)),
            ("mutations", lambda: check_mutations(binary)),
            ("random_base62", lambda: check_random_text(binary)),
            ("go_generated", lambda: check_go_generated(binary)),
            ("default", lambda: check_generated(binary, ksuid)),
            ("fast", lambda: check_generated(binary, FastGenerator())),
            ("object_round_trips", check_objects),
            ("shared_generator", check_threads),
            ("fuzz", fuzz),
        ]:
            print(f"Checking {name}...", file=sys.stderr, flush=True)
            report[name] = check()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
