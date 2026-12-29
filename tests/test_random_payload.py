import multiprocessing
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest

from cyksuid.v2 import Ksuid, Ksuid40, Ksuid48, ksuid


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


def test_replaced_urandom():
    subprocess.run(
        [sys.executable, "-c", """
import os
calls = []
def generate(size):
    calls.append(size)
    return bytes([size]) * size
os.urandom = generate
from cyksuid.v2 import Ksuid, Ksuid40, Ksuid48, ksuid
calls.clear()
assert ksuid().payload == bytes([16]) * 16
assert Ksuid40.from_timestamp(1600000000).payload == bytes([15]) * 15
assert ksuid(time_func=lambda: 1600000000, ksuid_cls=Ksuid48).payload == bytes([14]) * 14
assert calls == [16, 15, 14]
"""],
        check=True,
    )


def generate_payloads():
    result = []
    for _ in range(128):
        for cls in (Ksuid, Ksuid40, Ksuid48):
            for uid in (cls(), cls.from_timestamp(1600000000), ksuid(ksuid_cls=cls)):
                assert len(uid.payload) == cls.PAYLOAD_LENGTH_IN_BYTES
                result.append(uid.payload)
    return result


def test_concurrent_payloads():
    with ThreadPoolExecutor(max_workers=8) as pool:
        tasks = [pool.submit(generate_payloads) for _ in range(8)]
        payloads = [p for task in tasks for p in task.result()]
    assert len(set(payloads)) == len(payloads)


def send_payloads(conn):
    conn.send([ksuid().payload for _ in range(16)])


@pytest.mark.skipif("fork" not in multiprocessing.get_all_start_methods(), reason="needs fork")
def test_no_payload_reuse_after_fork():
    ctx = multiprocessing.get_context("fork")
    receiver, sender = ctx.Pipe(duplex=False)
    child = ctx.Process(target=send_payloads, args=(sender,))
    ksuid()
    child.start()
    try:
        parent_payloads = [ksuid().payload for _ in range(16)]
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
