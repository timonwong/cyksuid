import copy
import multiprocessing
import pickle
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest

from cyksuid.v2 import FastGenerator, Ksuid, Ksuid40, Ksuid48, ksuid, parse


@pytest.mark.parametrize("cls", [Ksuid, Ksuid40, Ksuid48])
def test_custom_random_source(cls):
    calls = []

    def generate(size):
        calls.append(size)
        return bytes([len(calls)]) * size

    size = cls.PAYLOAD_LENGTH_IN_BYTES
    for i in range(1, 33):
        uid = ksuid(ksuid_cls=cls, rand_func=generate)
        assert uid.payload == bytes([i]) * size
    assert calls == [size] * 32


def test_only_explicit_generators_batch_random_bytes():
    # The extension binds os.urandom at import, so isolate the spy from other tests.
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import os
calls = []
short_read = False
def generate(size):
    calls.append(size)
    return bytes(range(size - int(short_read)))
os.urandom = generate
from cyksuid import ksuid as v1
from cyksuid.v2 import FastGenerator, Ksuid, Ksuid40, Ksuid48, ksuid
calls.clear()
a, b = FastGenerator(), FastGenerator()
assert calls == []
first = a().payload
assert calls == [256]
assert ksuid().payload == bytes(range(16))
assert v1.ksuid().payload == bytes(range(16))
assert Ksuid().payload == bytes(range(16))
assert Ksuid40.from_timestamp(1600000000).payload == bytes(range(15))
assert ksuid(time_func=lambda: 1600000000, ksuid_cls=Ksuid48).payload == bytes(range(14))
assert calls == [256, 16, 16, 16, 15, 14]
calls.clear()
b()
assert calls == [256]
chunks = [first] + [a().payload for _ in range(15)]
assert chunks == [bytes(range(i, i + 16)) for i in range(240, -1, -16)]
assert calls == [256]
short_read = True
try:
    a()
except ValueError:
    pass
else:
    raise AssertionError('short refill was accepted')
short_read = False
assert len(a().payload) == 16
assert calls == [256, 256, 256]
""",
        ],
        check=True,
    )


def test_fast_generator_returns_standard_ksuids():
    generate = FastGenerator()
    ids = [generate() for _ in range(33)]
    for uid in ids:
        assert type(uid) is Ksuid
        assert len(uid.payload) == 16
        assert parse(str(uid)) == uid
    assert len({uid.payload for uid in ids}) == len(ids)


@pytest.mark.parametrize("duplicate", [copy.copy, copy.deepcopy, pickle.dumps])
def test_generator_state_cannot_be_duplicated(duplicate):
    generate = FastGenerator()
    generate()
    with pytest.raises(TypeError):
        duplicate(generate)


def test_concurrent_payloads():
    generate = FastGenerator()

    def batch():
        return [generate().payload for _ in range(1024)]

    with ThreadPoolExecutor(max_workers=8) as pool:
        tasks = [pool.submit(batch) for _ in range(8)]
        payloads = [p for task in tasks for p in task.result()]
    assert len(set(payloads)) == len(payloads)


def send_payloads(conn, generate):
    conn.send([generate().payload for _ in range(16)])


@pytest.mark.skipif("fork" not in multiprocessing.get_all_start_methods(), reason="needs fork")
def test_no_payload_reuse_after_fork():
    ctx = multiprocessing.get_context("fork")
    receiver, sender = ctx.Pipe(duplex=False)
    generate = FastGenerator()
    generate()
    child = ctx.Process(target=send_payloads, args=(sender, generate))
    child.start()
    try:
        parent_payloads = [generate().payload for _ in range(16)]
        assert receiver.poll(10)
        assert set(parent_payloads).isdisjoint(receiver.recv())
        child.join(10)
        assert child.exitcode == 0
    finally:
        if child.is_alive():
            child.terminate()
            child.join()
        receiver.close()
        sender.close()
