from cpython.bytes cimport PyBytes_FromStringAndSize


cdef int _fast_b62encode_into(char* dst, const uint8_t* src, size_t src_len) except -1:
    cdef int err_code = ksuid_b62_encode(dst, BASE62_ENCODED_LENGTH, src, src_len)

    # Checking error codes
    if err_code != 0:
        if err_code == ERR_B62_INSUFFICIENT_OUTPUT_BUFFER:
            raise ValueError("Insufficient output buffer size")  # pragma: no cover
        elif err_code == ERR_B62_INSUFFICIENT_INPUT_BUFFER:
            raise ValueError("Insufficient input buffer size")  # pragma: no cover
        elif err_code == ERR_B62_INVALID_INPUT:
            raise ValueError("Invalid input buffer")  # pragma: no cover
        else:
            raise ValueError("Unknown error: %d" % err_code)  # pragma: no cover

    return 0


cdef bytes _fast_b62encode(const uint8_t* src, size_t src_len):
    cdef char[BASE62_ENCODED_LENGTH] dst_buf
    _fast_b62encode_into(dst_buf, src, src_len)
    return PyBytes_FromStringAndSize(dst_buf, BASE62_ENCODED_LENGTH)


cdef int _fast_b62decode_into(uint8_t* dst, const char* src, size_t src_len) except -1:
    cdef int err_code = ksuid_b62_decode(dst, BASE62_BYTE_LENGTH, src, src_len)

    # Checking error codes
    if err_code != 0:
        if err_code == ERR_B62_INSUFFICIENT_OUTPUT_BUFFER:
            raise ValueError("Insufficient output buffer size")  # pragma: no cover
        elif err_code == ERR_B62_INSUFFICIENT_INPUT_BUFFER:
            raise ValueError("Insufficient input buffer size")  # pragma: no cover
        elif err_code == ERR_B62_INVALID_INPUT:
            raise ValueError("Invalid input buffer")  # pragma: no cover
        else:
            raise ValueError("Unknown error: %d" % err_code)  # pragma: no cover
    return 0


cdef bytes _fast_b62decode(const char* src, size_t src_len):
    cdef uint8_t[BASE62_BYTE_LENGTH] dst_buf
    _fast_b62decode_into(dst_buf, src, src_len)
    return PyBytes_FromStringAndSize(<char *>dst_buf, BASE62_BYTE_LENGTH)


def fast_b62encode(bytes src):
    return _fast_b62encode(src, len(src))


def fast_b62decode(bytes src):
    return _fast_b62decode(src, len(src))
