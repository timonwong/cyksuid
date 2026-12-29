"""Compare published KSUID packages in isolated environments after `make build`."""

import csv
import subprocess
import sys
from operator import attrgetter
from pathlib import Path
from statistics import median
from timeit import Timer

PACKAGES = ("svix-ksuid==0.7.0", "ksuid==1.3", "ksuid-python==2.0.0", "pyksuid==1.3")
TEXT = "Afwp2wWXH1RpvLDMXQkmZtUlWzr"
RAW = bytes.fromhex("4ad3aa48854628dde0bc87ce09309cfb61a2d0c3")
ROUNDS = 7


def workloads(package):
    # These distributions all install a module called ksuid, with different APIs.
    encode = str
    if package == "cyksuid":
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from cyksuid.v2 import FastGenerator, ksuid as generate, parse

        raw = bytes
    elif package.startswith("svix-ksuid=="):
        from ksuid import Ksuid as generate

        parse = generate.from_base62
        raw = bytes
    elif package.startswith("ksuid-python=="):
        from ksuid import KSUID as generate

        parse = generate.from_string
        raw = attrgetter("bytes")
    else:
        from ksuid import ksuid as generate

        raw = generate.bytes
        parse = None
        if package.startswith("pyksuid=="):
            parse = generate.fromBase62
            encode = generate.toBase62

    generated = generate()
    if len(raw(generated)) != 20:
        raise ValueError(f"{package}: expected a 20-byte ID")
    env = dict(generate=generate)
    cases = {"generate": "generate()"}
    if parse is not None:
        uid = parse(TEXT)
        if raw(uid) != RAW or encode(uid) != TEXT:
            raise ValueError(f"{package}: Base62 fixture mismatch")
        if raw(parse(encode(generated))) != raw(generated):
            raise ValueError(f"{package}: generated ID did not round-trip")
        env.update(parse=parse, encode=encode, text=TEXT, uid=uid)
        cases.update(
            generate_text="encode(generate())",
            parse="parse(text)",
            encode="encode(uid)",
            roundtrip="parse(encode(generate()))",
        )
    if package == "cyksuid":
        env["fast"] = FastGenerator()
        cases.update(
            generate_batched="fast()",
            generate_text_batched="encode(fast())",
            roundtrip_batched="parse(encode(fast()))",
        )
    return env, cases


def measure(package):
    env, cases = workloads(package)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    for name, expression in cases.items():
        timer = Timer(expression, globals=env)
        # Calibrate outside the samples so even the fastest case runs for ~300 ms.
        count = 1000
        elapsed = timer.timeit(count)
        while elapsed < 0.02:
            count *= 5
            elapsed = timer.timeit(count)
        count = max(1, round(count * 0.3 / elapsed))
        samples = [round(t * 1000) for t in timer.repeat(ROUNDS, count)]
        writer.writerow([package, name, count, *samples, round(median(samples) * 100_000 / count)])


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] in PACKAGES:
        measure(sys.argv[1])
    else:
        columns = ",".join(f"ms{i + 1}" for i in range(ROUNDS))
        print(f"implementation,operation,count,{columns},ms_per_100k")
        measure("cyksuid")
        sys.stdout.flush()
        for package in PACKAGES:
            subprocess.run(
                [
                    "uv", "run", "--isolated", "--no-project", "--python", sys.executable,
                    "--with", package, "python", "-I", __file__, package,
                ],
                check=True,
            )
