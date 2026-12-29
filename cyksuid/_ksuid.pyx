import os
import sys as _sys
from datetime import datetime, timezone

cimport cython
from cpython.unicode cimport PyUnicode_AsUTF8AndSize, PyUnicode_DecodeASCII
from cython.operator cimport dereference

from cyksuid.fast_base62 cimport (BASE62_BYTE_LENGTH, BASE62_ENCODED_LENGTH,
                                  _fast_b62decode_into, _fast_b62encode,
                                  _fast_b62encode_into)

BYTE_LENGTH = BASE62_BYTE_LENGTH
STRING_ENCODED_LENGTH = BASE62_ENCODED_LENGTH
# Empty KSUID sequence
EMPTY_BYTES = b'\x00' * BASE62_BYTE_LENGTH
# A bytes-encoded maximum value for a KSUID
MAX_ENCODED = b"aWgEPTl1tmebfsQzFP4bxwgy80V"

cdef _urandom = os.urandom
cdef _getpid = os.getpid
cdef bint _gil_enabled = not hasattr(_sys, '_is_gil_enabled') or _sys._is_gil_enabled()


cdef inline bint _uses_builtin_encoding(object uid) noexcept:
    # Subclasses can override either bytes or encoded.
    return type(uid) is Ksuid or type(uid) is Ksuid40 or type(uid) is Ksuid48


cdef class _KsuidMixin(object):
    BASE62_LENGTH = BASE62_ENCODED_LENGTH

    def __init__(self, *args, **kwargs):
        cdef bytes data
        cdef double ts
        cdef int64_t ts_ms

        if len(args) == 0:
            if len(kwargs) == 0:
                # No param given, generate a random payload
                data = _urandom(self.PAYLOAD_LENGTH_IN_BYTES)
            else:
                data = kwargs["payload"]

            self.uid_.assign_from_payload(data, len(data))
            return
        elif len(args) == 1:
            # only 1 param, assign it from raw
            data = args[0]
            self.uid_.assign(data, len(data))
            return
        elif len(args) == 2:
            # 2 params, assign it from timestamp and payload
            ts = args[0]
            ts_ms = <int64_t>(ts * 1000)
            data = args[1]
            self.uid_.assign(ts_ms, data, len(data))
            return

        raise ValueError("invalid number of arguments")  # pragma: no cover

    @classmethod
    def from_timestamp(cls, timestamp):
        cdef bytes payload = _urandom(cls.PAYLOAD_LENGTH_IN_BYTES)
        return cls(timestamp, payload)

    @classmethod
    def from_payload(cls, payload):
        return cls(payload=payload)

    @classmethod
    def from_timestamp_and_payload(cls, timestamp, payload):
        return cls(timestamp, payload)

    @classmethod
    def from_bytes(cls, raw):
        return cls(raw)

    @property
    def datetime(self):
        """Timestamp portion of the ID as a datetime.datetime object."""
        return datetime.fromtimestamp(self.timestamp, tz=timezone.utc)

    @property
    def timestamp_millis(self):
        """Timestamp portion of the ID in milliseconds."""
        return self.uid_.timestamp_millis()

    @property
    def timestamp(self):
        """Timestamp portion of the ID in seconds."""
        return self.uid_.timestamp_millis() / 1000.0

    @property
    def payload(self):
        """Payload portion of the ID."""
        cdef MemoryView pv = self.uid_.payload()
        return pv.data[:pv.size]

    @property
    def bytes(self):
        """Raw bytes representation of the ID."""
        cdef MemoryView pv = self.uid_.raw()
        return pv.data[:pv.size]

    @property
    def hex(self):
        """Hex encoded representation of the ID."""
        return self.bytes.hex()

    @property
    def encoded(self):
        """Base62 encoded representation of the ID."""
        cdef MemoryView raw
        if _uses_builtin_encoding(self):
            raw = self.uid_.raw()
            return _fast_b62encode(raw.data, raw.size)
        cdef bytes b = self.bytes
        return _fast_b62encode(b, len(b))

    def __hash__(self):
        return hash(self.bytes)

    def __bytes__(self):
        return self.bytes

    def __repr__(self):
        return 'KSUID(%r)' % str(self)

    def __str__(self):
        cdef char text[BASE62_ENCODED_LENGTH]
        cdef MemoryView raw
        if not _uses_builtin_encoding(self):
            return self.encoded.decode('ascii')
        raw = self.uid_.raw()
        _fast_b62encode_into(text, raw.data, raw.size)
        return PyUnicode_DecodeASCII(text, BASE62_ENCODED_LENGTH, NULL)

    def __bool__(self):
        return not self.uid_.empty()

    def __richcmp__(self, object other, int op):
        if not isinstance(other, _KsuidMixin):
            return NotImplemented

        cdef _KsuidMixin that = <_KsuidMixin>other
        if op == 0:  # <
            return dereference(self.uid_) < dereference(that.uid_)
        elif op == 2:  # ==
            return dereference(self.uid_) == dereference(that.uid_)
        elif op == 4:  # >
            return dereference(that.uid_) < dereference(self.uid_)
        elif op == 1:  # <=
            return dereference(self.uid_) <= dereference(that.uid_)
        elif op == 3:  # !=
            return dereference(self.uid_) != dereference(that.uid_)
        elif op == 5:  # >=
            return dereference(that.uid_) <= dereference(self.uid_)

    def __setattr__(self, name, value):
        raise TypeError('Ksuid objects are immutable')

    def __delattr__(self, name):
        raise TypeError('Ksuid objects are immutable')


cdef class Ksuid(_KsuidMixin):
    PAYLOAD_LENGTH_IN_BYTES = 16
    TIMESTAMP_LENGTH_IN_BYTES = 4

    def __cinit__(self):
        self.uid_ = new _Ksuid()

    def __dealloc__(self):
        del self.uid_


cdef class Ksuid40(_KsuidMixin):
    PAYLOAD_LENGTH_IN_BYTES = 15
    TIMESTAMP_LENGTH_IN_BYTES = 5

    def __cinit__(self):
        self.uid_ = new _Ksuid40()

    def __dealloc__(self):
        del self.uid_


cdef class Ksuid48(_KsuidMixin):
    PAYLOAD_LENGTH_IN_BYTES = 14
    TIMESTAMP_LENGTH_IN_BYTES = 6

    def __cinit__(self):
        self.uid_ = new _Ksuid48()

    def __dealloc__(self):
        del self.uid_


@cython.final
cdef class FastGenerator:
    """Generate standard KSUIDs using a private batch of random payloads.

    Reuse the instance across calls. Create a new instance after restoring
    a process snapshot, since the process ID may not change.
    """
    cdef bytes _pool
    cdef long long _pid
    cdef Py_ssize_t _available

    def __reduce__(self):
        # A copy would issue the same unused payloads as the original generator.
        raise TypeError("FastGenerator cannot be copied or pickled")

    # Tracing must not run Python between reserving and reading a slice.
    @cython.linetrace(False)
    def __call__(self):
        if not _gil_enabled:
            return Ksuid()

        cdef long long pid = _getpid()
        cdef bytes batch
        # A fork copies unused bytes. A concurrent refill may discard a batch
        # while urandom releases the GIL, but cannot consume a slice twice.
        if self._pid != pid or self._available == 0:
            batch = _urandom(256)
            if len(batch) != 256:
                raise ValueError("expected 256 random bytes")
            self._pool = batch
            self._pid = pid
            self._available = 256

        # Keep this batch alive even if allocating the ID triggers another refill.
        batch = self._pool
        self._available -= 16
        cdef Py_ssize_t offset = self._available
        cdef Ksuid uid = Ksuid.__new__(Ksuid)
        cdef const uint8_t* data = batch
        uid.uid_.assign_from_payload(data + offset, 16)
        return uid


def ksuid(time_func=None, rand_func=None, ksuid_cls=Ksuid):
    """Factory to construct KSUID objects.

    :param callable time_func: function for generating time, defaults to time.time.
    :param callable rand_func: function for generating random bytes, defaults to os.urandom.
    :param callable ksuid_cls: KSUID class, defaults to Ksuid.
    """

    if time_func is None and rand_func is None:
        return ksuid_cls()

    if rand_func is None:
        rand_func = _urandom

    cdef bytes payload = rand_func(ksuid_cls.PAYLOAD_LENGTH_IN_BYTES)
    if time_func is None:
        return ksuid_cls(payload=payload)

    cdef double ts = time_func()
    return ksuid_cls(ts, payload)


def parse(object s, object ksuid_cls=None):
    """Parse KSUID from a base62 encoded string."""

    cdef const char* buf
    cdef Py_ssize_t buf_size
    cdef uint8_t raw[BASE62_BYTE_LENGTH]
    cdef _KsuidMixin uid
    if isinstance(s, str):
        buf = PyUnicode_AsUTF8AndSize(s, &buf_size)
    elif isinstance(s, bytes):
        buf = <bytes>s
        buf_size = len(<bytes>s)
    else:
        raise TypeError("Expect str or bytes, got %r" % type(s))

    if buf_size != BASE62_ENCODED_LENGTH:
        raise TypeError("invalid encoded KSUID string")

    if not ksuid_cls:
        ksuid_cls = Ksuid
    _fast_b62decode_into(raw, buf, buf_size)
    # Only the built-in constructors are known to do a plain raw assignment.
    if ksuid_cls is Ksuid:
        uid = Ksuid.__new__(Ksuid)
    elif ksuid_cls is Ksuid40:
        uid = Ksuid40.__new__(Ksuid40)
    elif ksuid_cls is Ksuid48:
        uid = Ksuid48.__new__(Ksuid48)
    else:
        return ksuid_cls(raw[:BASE62_BYTE_LENGTH])
    uid.uid_.assign(raw, BASE62_BYTE_LENGTH)
    return uid


# Represents a completely empty (invalid) KSUID
Empty = Ksuid(EMPTY_BYTES)
