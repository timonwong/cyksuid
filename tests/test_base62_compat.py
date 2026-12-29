import random

import pytest

from cyksuid.fast_base62 import fast_b62decode, fast_b62encode
from cyksuid.v2 import MAX_ENCODED, Ksuid, Ksuid40, Ksuid48, parse

ALPHABET = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"


def reference_encode(value):
    result = bytearray(27)
    for i in reversed(range(27)):
        value, digit = divmod(value, 62)
        result[i] = ALPHABET[digit]
    return bytes(result)


def test_base62_carries_and_padding():
    rng = random.Random(42)
    values = [0, (1 << 160) - 1]
    for base, digits in [(2, 160), (62, 27)]:
        for i in range(1, digits):
            values.extend([base**i - 1, base**i, base**i + 1])
    values.extend(rng.getrandbits(160) for _ in range(1000))
    for value in values:
        raw = value.to_bytes(20, "big")
        encoded = reference_encode(value)
        assert fast_b62encode(raw) == encoded
        assert fast_b62decode(encoded) == raw
        uid = parse(encoded.decode("ascii"))
        assert uid.bytes == raw
        assert uid.encoded == encoded
        assert str(uid) == encoded.decode("ascii")


@pytest.mark.parametrize("cls", [Ksuid, Ksuid40, Ksuid48])
def test_encoding_respects_subclass_properties(cls):
    raw = bytes(range(20))
    uid = cls(raw)
    assert type(uid.encoded) is bytes
    assert str(uid) == fast_b62encode(raw).decode("ascii")

    class CustomBytes(cls):
        @property
        def bytes(self):
            return bytes(20)

    class CustomEncoding(cls):
        @property
        def encoded(self):
            return b"custom"

    assert CustomBytes(raw).encoded == b"0" * 27
    assert str(CustomBytes(raw)) == "0" * 27
    assert str(CustomEncoding(raw)) == "custom"
    assert repr(CustomEncoding(raw)) == "KSUID('custom')"


@pytest.mark.parametrize("decode", [fast_b62decode, parse])
def test_decode_errors_and_legacy_ascii(decode):
    # Non-alphanumeric ASCII historically maps to digit 255, even for NUL.
    for i in range(27):
        encoded = b"0" * i + b"!" + b"0" * (26 - i)
        value = 255 * 62 ** (26 - i)
        if value < 1 << 160:
            assert bytes(decode(encoded)) == value.to_bytes(20, "big")
        else:
            with pytest.raises(ValueError, match="Insufficient output buffer size"):
                decode(encoded)
        with pytest.raises(ValueError, match="Invalid input buffer"):
            decode(b"z" * i + b"\xff" + b"z" * (26 - i))
    assert bytes(decode(b"0" * 26 + b"\x00")) == bytes(19) + b"\xff"
    for encoded in [MAX_ENCODED[:-1] + b"W", b"z" * 27, b"!" * 27]:
        with pytest.raises(ValueError, match="Insufficient output buffer size"):
            decode(encoded)


def test_parse_utf8_byte_length():
    with pytest.raises(TypeError, match="invalid encoded KSUID string"):
        parse("0" * 26 + "é")
    with pytest.raises(ValueError, match="Invalid input buffer"):
        parse("0" * 25 + "é")
    with pytest.raises(UnicodeEncodeError):
        parse("0" * 26 + "\ud800")


@pytest.mark.parametrize("cls", [Ksuid, Ksuid40, Ksuid48])
def test_parse_constructor_dispatch(cls):
    raw = bytes(range(20))
    encoded = fast_b62encode(raw)
    uid = parse(encoded, ksuid_cls=cls)
    assert type(uid) is cls
    assert uid.bytes == raw

    class Custom(cls):
        def __init__(self, data):
            assert type(data) is bytes
            super().__init__(data[::-1])

    assert parse(encoded, ksuid_cls=Custom).bytes == raw[::-1]
    assert parse(encoded, ksuid_cls=lambda data: data) == raw
