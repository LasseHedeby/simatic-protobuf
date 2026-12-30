"""Comprehensive TiaUnitTest pytest suite for simatic-protobuf (LProto).

Covers all 16 pure encoder/decoder FCs, both PLCopen async FBs (LProto_EncodeMessage &
LProto_DecodeMessage), and the nested ExampleTelemetryCodec round-trip FB against
canonical Protocol Buffers (proto3) golden wire vectors.

Run against a Windows TiaUnitTest Agent (S7-PLCSIM Advanced V8.0+):
    python3 tests/build_vsmc.py --template Empty_S7_1500
    pytest tests/test_lproto_unit.py -v
"""

from __future__ import annotations

import pytest
from tiaut import IecValue, approx

from tests.conftest import (
    BLOCK_DECODE_BYTES,
    BLOCK_DECODE_FIELD,
    BLOCK_DECODE_FIXED32,
    BLOCK_DECODE_FIXED64,
    BLOCK_DECODE_MESSAGE,
    BLOCK_DECODE_STRING,
    BLOCK_DECODE_VARINT,
    BLOCK_ENCODE_BYTES,
    BLOCK_ENCODE_FIELD,
    BLOCK_ENCODE_FIXED32,
    BLOCK_ENCODE_FIXED64,
    BLOCK_ENCODE_MESSAGE,
    BLOCK_ENCODE_STRING,
    BLOCK_ENCODE_VARINT,
    BLOCK_FIND_FIELD,
    BLOCK_NONE,
    BLOCK_SKIP_UNKNOWN,
    BLOCK_TELEMETRY_EXAMPLE,
    BLOCK_UNZIGZAG,
    BLOCK_ZIGZAG,
    DEFAULT_VSMC,
    ERR_BUFFER_OVERFLOW,
    ERR_INVALID_BYTES_LEN,
    ERR_INVALID_FIELD_NUM,
    ERR_INVALID_FIELD_TYPE,
    ERR_INVALID_PARAM,
    ERR_INVALID_TAG,
    ERR_MALFORMED_VARINT,
    ERR_SOURCE_BOUNDS,
    ERR_STRING_TOO_LONG,
    ERR_TRUNCATED_MESSAGE,
    ERR_UNKNOWN_FIELD,
    ERR_UNSUPPORTED_WIRE,
    ERR_WIRE_TYPE_MISMATCH,
    FIELD_BOOL,
    FIELD_BYTES,
    FIELD_DOUBLE,
    FIELD_FLOAT,
    FIELD_INT64,
    FIELD_MESSAGE,
    FIELD_SINT64,
    FIELD_STRING,
    FIELD_UINT64,
    STATUS_NO_CALL,
    STATUS_OK,
    WIRE_I32,
    WIRE_I64,
    WIRE_LEN,
    WIRE_VARINT,
    LProtoHarness,
    double_to_u64,
    float_to_u32,
    py_encode_f32,
    py_encode_f64,
    py_encode_len_delimited,
    py_encode_varint,
    py_tag,
    py_unzigzag,
    py_zigzag,
)

pytestmark = pytest.mark.tiaut(
    vsmc=str(DEFAULT_VSMC),
    cpu_type="S7_1500",
    dbs=["LProtoTestControl"],
    reset="snapshot_restore",
)


# ===========================================================================
# 1. ZigZag / UnZigZag
# ===========================================================================

@pytest.mark.parametrize(
    "signed_val",
    [
        0,
        -1,
        1,
        -2,
        2,
        -42,
        42,
        2_147_483_647,
        -2_147_483_648,
        9_223_372_036_854_775_807,   # LInt max
        -9_223_372_036_854_775_808,  # LInt min -> 0xFFFF_FFFF_FFFF_FFFF
    ],
)
def test_zigzag_and_unzigzag_roundtrip(harness: LProtoHarness, signed_val: int) -> None:
    expected_bits = py_zigzag(signed_val)

    harness.call_fc(BLOCK_ZIGZAG, {"prim.inInt64": IecValue(signed_val, "LINT")})
    actual_bits = harness.plc.read(harness.tag("prim.outBits64"))
    assert actual_bits == expected_bits

    harness.call_fc(BLOCK_UNZIGZAG, {"prim.inBits64": IecValue(expected_bits, "LWORD")})
    decoded_val = harness.plc.read(harness.tag("prim.outInt64"))
    assert decoded_val == signed_val == py_unzigzag(expected_bits)


# ===========================================================================
# 2. Varint Encode & Decode
# ===========================================================================

@pytest.mark.parametrize(
    "raw_value",
    [
        0,
        1,
        127,
        128,
        150,                     # Canonical proto3 docs example: 96 01
        300,                     # AC 02
        16_384,
        1_735_120_000,
        0x7FFF_FFFF_FFFF_FFFF,
        0xFFFF_FFFF_FFFF_FFFF,   # Maximum 10-byte 64-bit varint
    ],
)
def test_varint_encode_decode_golden_vectors(harness: LProtoHarness, raw_value: int) -> None:
    expected = py_encode_varint(raw_value)

    harness.call_fc(
        BLOCK_ENCODE_VARINT,
        {
            "prim.inBits64": IecValue(raw_value, "LWORD"),
            "prim.writeIndex": IecValue(0, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == STATUS_OK
    assert harness.plc.read(harness.tag("prim.writeIndex")) == len(expected)
    assert harness.read_bytes("buffer", len(expected)) == expected

    harness.call_fc(
        BLOCK_DECODE_VARINT,
        {
            "prim.readIndex": IecValue(0, "DINT"),
            "prim.endIndex": IecValue(len(expected) - 1, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == STATUS_OK
    assert harness.plc.read(harness.tag("prim.readIndex")) == len(expected)
    assert harness.plc.read(harness.tag("prim.outBits64")) == raw_value


def test_varint_encode_overflow_rolls_back_write_index(harness: LProtoHarness) -> None:
    # Buffer is 0..127; encoding 2-byte varint (150) at index 127 must fail & rollback
    harness.call_fc(
        BLOCK_ENCODE_VARINT,
        {
            "prim.inBits64": IecValue(150, "LWORD"),
            "prim.writeIndex": IecValue(127, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == ERR_BUFFER_OVERFLOW
    assert harness.plc.read(harness.tag("prim.writeIndex")) == 127


def test_varint_decode_rejects_truncated_and_malformed_10th_byte(harness: LProtoHarness) -> None:
    # Truncated varint (MSB continuation bit set on last byte in slice)
    harness.write_bytes("buffer", bytes([0x96]), offset=4)
    harness.call_fc(
        BLOCK_DECODE_VARINT,
        {
            "prim.readIndex": IecValue(4, "DINT"),
            "prim.endIndex": IecValue(4, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == ERR_TRUNCATED_MESSAGE
    assert harness.plc.read(harness.tag("prim.readIndex")) == 4
    assert harness.plc.read(harness.tag("prim.outBits64")) == 0

    # Malformed 10th byte (> 0x01 overflows 64 bits)
    bad_10 = bytes([0xFF] * 9 + [0x02])
    harness.write_bytes("buffer", bad_10, offset=10)
    harness.call_fc(
        BLOCK_DECODE_VARINT,
        {
            "prim.readIndex": IecValue(10, "DINT"),
            "prim.endIndex": IecValue(19, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == ERR_MALFORMED_VARINT
    assert harness.plc.read(harness.tag("prim.readIndex")) == 10
    assert harness.plc.read(harness.tag("prim.outBits64")) == 0


# ===========================================================================
# 3. Fixed32 & Fixed64 (Little-Endian IEEE 754)
# ===========================================================================

def test_fixed32_encode_decode_and_bounds(harness: LProtoHarness) -> None:
    bits = float_to_u32(23.5)  # 0x41BC0000 -> 00 00 BC 41
    expected = py_encode_f32(23.5)

    harness.call_fc(
        BLOCK_ENCODE_FIXED32,
        {
            "prim.inBits32": IecValue(bits, "DWORD"),
            "prim.writeIndex": IecValue(2, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == STATUS_OK
    assert harness.plc.read(harness.tag("prim.writeIndex")) == 6
    assert harness.read_bytes("buffer", 4, offset=2) == expected

    harness.call_fc(
        BLOCK_DECODE_FIXED32,
        {
            "prim.readIndex": IecValue(2, "DINT"),
            "prim.endIndex": IecValue(5, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == STATUS_OK
    assert harness.plc.read(harness.tag("prim.readIndex")) == 6
    assert harness.plc.read(harness.tag("prim.outBits32")) == bits

    # Truncated fixed32 (only 3 bytes available)
    harness.call_fc(
        BLOCK_DECODE_FIXED32,
        {
            "prim.readIndex": IecValue(2, "DINT"),
            "prim.endIndex": IecValue(4, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == ERR_TRUNCATED_MESSAGE
    assert harness.plc.read(harness.tag("prim.readIndex")) == 2

    # Overflow fixed32 at index 125 (needs 125..128, upper bound is 127)
    harness.call_fc(
        BLOCK_ENCODE_FIXED32,
        {
            "prim.inBits32": IecValue(bits, "DWORD"),
            "prim.writeIndex": IecValue(125, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == ERR_BUFFER_OVERFLOW
    assert harness.plc.read(harness.tag("prim.writeIndex")) == 125


def test_fixed64_encode_decode_and_bounds(harness: LProtoHarness) -> None:
    bits = double_to_u64(3.141592653589793)
    expected = py_encode_f64(3.141592653589793)

    harness.call_fc(
        BLOCK_ENCODE_FIXED64,
        {
            "prim.inBits64": IecValue(bits, "LWORD"),
            "prim.writeIndex": IecValue(0, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == STATUS_OK
    assert harness.plc.read(harness.tag("prim.writeIndex")) == 8
    assert harness.read_bytes("buffer", 8, offset=0) == expected

    harness.call_fc(
        BLOCK_DECODE_FIXED64,
        {
            "prim.readIndex": IecValue(0, "DINT"),
            "prim.endIndex": IecValue(7, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == STATUS_OK
    assert harness.plc.read(harness.tag("prim.readIndex")) == 8
    assert harness.plc.read(harness.tag("prim.outBits64")) == bits

    # Overflow at index 121 (needs 121..128)
    harness.call_fc(
        BLOCK_ENCODE_FIXED64,
        {
            "prim.inBits64": IecValue(bits, "LWORD"),
            "prim.writeIndex": IecValue(121, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == ERR_BUFFER_OVERFLOW
    assert harness.plc.read(harness.tag("prim.writeIndex")) == 121


# ===========================================================================
# 4. String & Bytes Primitives
# ===========================================================================

@pytest.mark.parametrize("text", ["", "PLC-01", "A" * 64])
def test_string_encode_decode_roundtrip(harness: LProtoHarness, text: str) -> None:
    expected = py_encode_len_delimited(text.encode("ascii"))

    harness.call_fc(
        BLOCK_ENCODE_STRING,
        {
            "prim.inText": text,
            "prim.writeIndex": IecValue(0, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == STATUS_OK
    assert harness.plc.read(harness.tag("prim.writeIndex")) == len(expected)
    assert harness.read_bytes("buffer", len(expected)) == expected

    harness.call_fc(
        BLOCK_DECODE_STRING,
        {
            "prim.readIndex": IecValue(0, "DINT"),
            "prim.endIndex": IecValue(len(expected) - 1, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == STATUS_OK
    assert harness.plc.read(harness.tag("prim.readIndex")) == len(expected)
    assert harness.plc.read(harness.tag("prim.outText")) == text


def test_string_decode_rejects_over_64_bytes(harness: LProtoHarness) -> None:
    overlong = py_encode_len_delimited(b"X" * 65)
    harness.write_bytes("buffer", overlong, offset=0)

    harness.call_fc(
        BLOCK_DECODE_STRING,
        {
            "prim.readIndex": IecValue(0, "DINT"),
            "prim.endIndex": IecValue(len(overlong) - 1, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == ERR_STRING_TOO_LONG
    assert harness.plc.read(harness.tag("prim.readIndex")) == 0
    assert harness.plc.read(harness.tag("prim.outText")) == ""


def test_bytes_encode_decode_and_guard_errors(harness: LProtoHarness) -> None:
    payload = bytes([0xDE, 0xAD, 0xBE, 0xEF])
    harness.write_bytes("payloadBuffer", payload, offset=10)

    harness.call_fc(
        BLOCK_ENCODE_BYTES,
        {
            "prim.sourceOffset": IecValue(10, "DINT"),
            "prim.byteLength": IecValue(4, "DINT"),
            "prim.writeIndex": IecValue(3, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == STATUS_OK
    assert harness.plc.read(harness.tag("prim.writeIndex")) == 8
    assert harness.read_bytes("buffer", 5, offset=3) == bytes([0x04]) + payload

    # Zero-copy decode returns offset=4 (right after length byte), length=4
    harness.call_fc(
        BLOCK_DECODE_BYTES,
        {
            "prim.readIndex": IecValue(3, "DINT"),
            "prim.endIndex": IecValue(7, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == STATUS_OK
    assert harness.plc.read(harness.tag("prim.outBytesOffset")) == 4
    assert harness.plc.read(harness.tag("prim.outBytesLength")) == 4
    assert harness.plc.read(harness.tag("prim.readIndex")) == 8

    # Negative byteLength -> ERR_INVALID_BYTES_LEN
    harness.call_fc(
        BLOCK_ENCODE_BYTES,
        {
            "prim.sourceOffset": IecValue(0, "DINT"),
            "prim.byteLength": IecValue(-1, "DINT"),
            "prim.writeIndex": IecValue(0, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == ERR_INVALID_BYTES_LEN

    # Source out of payloadBuffer bounds (0..63) -> ERR_SOURCE_BOUNDS
    harness.call_fc(
        BLOCK_ENCODE_BYTES,
        {
            "prim.sourceOffset": IecValue(62, "DINT"),
            "prim.byteLength": IecValue(4, "DINT"),
            "prim.writeIndex": IecValue(0, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == ERR_SOURCE_BOUNDS


# ===========================================================================
# 5. SkipUnknownField & FindFieldIndex
# ===========================================================================

@pytest.mark.parametrize(
    ("wire_type", "payload", "expected_status", "expected_advance"),
    [
        (WIRE_VARINT, bytes([0x96, 0x01]), STATUS_OK, 2),
        (WIRE_I64, bytes([1, 2, 3, 4, 5, 6, 7, 8]), STATUS_OK, 8),
        (WIRE_LEN, bytes([0x03, 0xAA, 0xBB, 0xCC]), STATUS_OK, 4),
        (WIRE_I32, bytes([0x11, 0x22, 0x33, 0x44]), STATUS_OK, 4),
        (3, bytes([0x00]), ERR_UNSUPPORTED_WIRE, 0),
        (4, bytes([0x00]), ERR_UNSUPPORTED_WIRE, 0),
        (6, bytes([0x00]), ERR_UNSUPPORTED_WIRE, 0),
        (7, bytes([0x00]), ERR_UNSUPPORTED_WIRE, 0),
    ],
)
def test_skip_unknown_field_wire_types(
    harness: LProtoHarness,
    wire_type: int,
    payload: bytes,
    expected_status: int,
    expected_advance: int,
) -> None:
    harness.write_bytes("buffer", payload, offset=0)
    harness.call_fc(
        BLOCK_SKIP_UNKNOWN,
        {
            "prim.wireType": IecValue(wire_type, "USINT"),
            "prim.readIndex": IecValue(0, "DINT"),
            "prim.endIndex": IecValue(len(payload) - 1, "DINT"),
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == expected_status
    assert harness.plc.read(harness.tag("prim.readIndex")) == expected_advance


def test_find_field_index(harness: LProtoHarness) -> None:
    harness.set_field("fields[0]", field_number=10, field_type=FIELD_INT64)
    harness.set_field("fields[1]", field_number=20, field_type=FIELD_STRING)
    harness.set_field("fields[2]", field_number=30, field_type=FIELD_BOOL)

    # Match middle element
    harness.call_fc(
        BLOCK_FIND_FIELD,
        {"prim.fieldNumber": IecValue(20, "DINT"), "prim.fieldCount": IecValue(3, "DINT")},
    )
    assert harness.plc.read(harness.tag("prim.outIsFound")) is True
    assert harness.plc.read(harness.tag("prim.outFieldIndex")) == 1

    # Not found
    harness.call_fc(
        BLOCK_FIND_FIELD,
        {"prim.fieldNumber": IecValue(99, "DINT"), "prim.fieldCount": IecValue(3, "DINT")},
    )
    assert harness.plc.read(harness.tag("prim.outIsFound")) is False

    # Zero fieldCount guard (CC032)
    harness.call_fc(
        BLOCK_FIND_FIELD,
        {"prim.fieldNumber": IecValue(10, "DINT"), "prim.fieldCount": IecValue(0, "DINT")},
    )
    assert harness.plc.read(harness.tag("prim.outIsFound")) is False


# ===========================================================================
# 6. EncodeField & DecodeField Validation, Defaults & Unknown Fields
# ===========================================================================

def test_encode_field_proto3_default_omission_and_validation(harness: LProtoHarness) -> None:
    # Default int64 = 0 omitted when includeDefaults = FALSE
    harness.set_field("singleField", field_number=1, field_type=FIELD_INT64, int64_value=0)
    harness.call_fc(
        BLOCK_ENCODE_FIELD,
        {"prim.includeDefaults": False, "prim.writeIndex": IecValue(0, "DINT")},
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == STATUS_OK
    assert harness.plc.read(harness.tag("prim.writeIndex")) == 0

    # Emitted when includeDefaults = TRUE -> [0x08, 0x00]
    harness.call_fc(
        BLOCK_ENCODE_FIELD,
        {"prim.includeDefaults": True, "prim.writeIndex": IecValue(0, "DINT")},
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == STATUS_OK
    assert harness.plc.read(harness.tag("prim.writeIndex")) == 2
    assert harness.read_bytes("buffer", 2) == bytes([0x08, 0x00])

    # Present empty embedded sub-message emits [tag][0x00] even when includeDefaults = FALSE
    harness.set_field(
        "singleField",
        field_number=3,
        field_type=FIELD_MESSAGE,
        is_present=True,
        bytes_offset=0,
        bytes_length=0,
    )
    harness.call_fc(
        BLOCK_ENCODE_FIELD,
        {"prim.includeDefaults": False, "prim.writeIndex": IecValue(0, "DINT")},
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == STATUS_OK
    assert harness.plc.read(harness.tag("prim.writeIndex")) == 2
    assert harness.read_bytes("buffer", 2) == bytes([0x1A, 0x00])

    # Reserved Protobuf field number (19000..19999) rejected with ERR_INVALID_FIELD_NUM
    harness.set_field("singleField", field_number=19500, field_type=FIELD_INT64, int64_value=1)
    harness.call_fc(
        BLOCK_ENCODE_FIELD,
        {"prim.includeDefaults": False, "prim.writeIndex": IecValue(0, "DINT")},
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == ERR_INVALID_FIELD_NUM

    # Unsupported fieldType rejected with ERR_INVALID_FIELD_TYPE
    harness.set_field("singleField", field_number=1, field_type=99, int64_value=1)
    harness.call_fc(
        BLOCK_ENCODE_FIELD,
        {"prim.includeDefaults": False, "prim.writeIndex": IecValue(0, "DINT")},
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == ERR_INVALID_FIELD_TYPE


def test_decode_field_mismatch_unknown_and_invalid_tag(harness: LProtoHarness) -> None:
    harness.set_field("fields[0]", field_number=1, field_type=FIELD_UINT64)

    # Wire type mismatch: field 1 expects varint (0), stream has I32 (5)
    wire_mismatch = py_tag(1, WIRE_I32) + py_encode_f32(1.0)
    harness.write_bytes("buffer", wire_mismatch, offset=0)
    harness.call_fc(
        BLOCK_DECODE_FIELD,
        {
            "prim.fieldCount": IecValue(1, "DINT"),
            "prim.readIndex": IecValue(0, "DINT"),
            "prim.endIndex": IecValue(len(wire_mismatch) - 1, "DINT"),
            "prim.allowUnknownFields": True,
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == ERR_WIRE_TYPE_MISMATCH
    assert harness.plc.read(harness.tag("prim.readIndex")) == 0
    assert harness.plc.read(harness.tag("prim.outWasDecoded")) is False

    # Unknown field 77: skipped when allowUnknownFields=TRUE, rejected when FALSE
    unknown_wire = py_tag(77, WIRE_VARINT) + py_encode_varint(1234)
    harness.write_bytes("buffer", unknown_wire, offset=0)
    harness.call_fc(
        BLOCK_DECODE_FIELD,
        {
            "prim.fieldCount": IecValue(1, "DINT"),
            "prim.readIndex": IecValue(0, "DINT"),
            "prim.endIndex": IecValue(len(unknown_wire) - 1, "DINT"),
            "prim.allowUnknownFields": True,
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == STATUS_OK
    assert harness.plc.read(harness.tag("prim.outWasUnknown")) is True
    assert harness.plc.read(harness.tag("prim.outWasDecoded")) is False
    assert harness.plc.read(harness.tag("prim.readIndex")) == len(unknown_wire)

    harness.call_fc(
        BLOCK_DECODE_FIELD,
        {
            "prim.fieldCount": IecValue(1, "DINT"),
            "prim.readIndex": IecValue(0, "DINT"),
            "prim.endIndex": IecValue(len(unknown_wire) - 1, "DINT"),
            "prim.allowUnknownFields": False,
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == ERR_UNKNOWN_FIELD
    assert harness.plc.read(harness.tag("prim.readIndex")) == 0

    # Invalid reserved tag 19000 on wire -> ERR_INVALID_TAG
    bad_tag_wire = py_tag(19000, WIRE_VARINT) + bytes([0x01])
    harness.write_bytes("buffer", bad_tag_wire, offset=0)
    harness.call_fc(
        BLOCK_DECODE_FIELD,
        {
            "prim.fieldCount": IecValue(1, "DINT"),
            "prim.readIndex": IecValue(0, "DINT"),
            "prim.endIndex": IecValue(len(bad_tag_wire) - 1, "DINT"),
            "prim.allowUnknownFields": True,
        },
    )
    assert harness.plc.read(harness.tag("prim.retStatus")) == ERR_INVALID_TAG
    assert harness.plc.read(harness.tag("prim.readIndex")) == 0


# ===========================================================================
# 7. LProto_EncodeMessage & LProto_DecodeMessage (PLCopen Async FBs)
# ===========================================================================

def test_encode_and_decode_message_single_scan_all_scalar_types(harness: LProtoHarness) -> None:
    """Small message (fieldCount <= fieldsPerCycle) completes in 1 OB1 scan per CC030."""
    raw_crc = bytes([0xA5, 0x5A])
    harness.write_bytes("payloadBuffer", raw_crc, offset=0)

    harness.set_field("fields[0]", field_number=1, field_type=FIELD_INT64, int64_value=-123456)
    harness.set_field("fields[1]", field_number=2, field_type=FIELD_UINT64, uint64_value=9876543210)
    harness.set_field("fields[2]", field_number=3, field_type=FIELD_SINT64, int64_value=-42)
    harness.set_field("fields[3]", field_number=4, field_type=FIELD_BOOL, bool_value=True)
    harness.set_field("fields[4]", field_number=5, field_type=FIELD_FLOAT, real_value=23.5)
    harness.set_field("fields[5]", field_number=6, field_type=FIELD_DOUBLE, lreal_value=-123.456789)
    harness.set_field("fields[6]", field_number=7, field_type=FIELD_STRING, string_value="S7-1500")
    harness.set_field("fields[7]", field_number=8, field_type=FIELD_BYTES, bytes_offset=0, bytes_length=2)

    expected_wire = (
        py_tag(1, WIRE_VARINT) + py_encode_varint(-123456)
        + py_tag(2, WIRE_VARINT) + py_encode_varint(9876543210)
        + py_tag(3, WIRE_VARINT) + py_encode_varint(py_zigzag(-42))
        + py_tag(4, WIRE_VARINT) + py_encode_varint(1)
        + py_tag(5, WIRE_I32) + py_encode_f32(23.5)
        + py_tag(6, WIRE_I64) + py_encode_f64(-123.456789)
        + py_tag(7, WIRE_LEN) + py_encode_len_delimited(b"S7-1500")
        + py_tag(8, WIRE_LEN) + py_encode_len_delimited(raw_crc)
    )

    # Single OB1 scan encodes all 8 fields (CC030 sequential IF fast path)
    harness.call_fc(
        BLOCK_ENCODE_MESSAGE,
        {
            "encodeMsg.execute": True,
            "encodeMsg.fieldCount": IecValue(8, "DINT"),
            "encodeMsg.includeDefaults": False,
            "encodeMsg.fieldsPerCycle": IecValue(16, "DINT"),
        },
        cycles=1,
    )
    assert harness.plc.read(harness.tag("encodeMsg.done")) is True
    assert harness.plc.read(harness.tag("encodeMsg.busy")) is False
    assert harness.plc.read(harness.tag("encodeMsg.error")) is False
    assert harness.plc.read(harness.tag("encodeMsg.status")) == STATUS_OK

    encoded_len = harness.plc.read(harness.tag("encodeMsg.encodedLength"))
    assert encoded_len == len(expected_wire)
    assert harness.read_bytes("buffer", encoded_len) == expected_wire

    # Clear all field values (keep only fieldNumber + fieldType schema) and decode in 1 OB1 scan
    for idx, ftype in enumerate(
        (FIELD_INT64, FIELD_UINT64, FIELD_SINT64, FIELD_BOOL, FIELD_FLOAT, FIELD_DOUBLE, FIELD_STRING, FIELD_BYTES)
    ):
        harness.set_field(f"fields[{idx}]", field_number=idx + 1, field_type=ftype)

    harness.call_fc(
        BLOCK_DECODE_MESSAGE,
        {
            "decodeMsg.execute": True,
            "decodeMsg.startOffset": IecValue(0, "DINT"),
            "decodeMsg.messageLength": IecValue(encoded_len, "DINT"),
            "decodeMsg.fieldCount": IecValue(8, "DINT"),
            "decodeMsg.allowUnknownFields": True,
            "decodeMsg.fieldsPerCycle": IecValue(16, "DINT"),
        },
        cycles=1,
    )
    assert harness.plc.read(harness.tag("decodeMsg.done")) is True
    assert harness.plc.read(harness.tag("decodeMsg.error")) is False
    assert harness.plc.read(harness.tag("decodeMsg.status")) == STATUS_OK
    assert harness.plc.read(harness.tag("decodeMsg.decodedFieldCount")) == 8
    assert harness.plc.read(harness.tag("decodeMsg.unknownFieldCount")) == 0

    f0 = harness.read_field("fields[0]")
    f1 = harness.read_field("fields[1]")
    f2 = harness.read_field("fields[2]")
    f3 = harness.read_field("fields[3]")
    f4 = harness.read_field("fields[4]")
    f5 = harness.read_field("fields[5]")
    f6 = harness.read_field("fields[6]")
    f7 = harness.read_field("fields[7]")

    assert f0["isPresent"] is True and f0["int64Value"] == -123456
    assert f1["isPresent"] is True and f1["uint64Value"] == 9876543210
    assert f2["isPresent"] is True and f2["int64Value"] == -42
    assert f3["isPresent"] is True and f3["boolValue"] is True
    assert f4["isPresent"] is True and f4["realValue"] == approx(23.5, abs=1e-5)
    assert f5["isPresent"] is True and f5["lrealValue"] == approx(-123.456789, abs=1e-9)
    assert f6["isPresent"] is True and f6["stringValue"] == "S7-1500"
    assert f7["isPresent"] is True and f7["bytesLength"] == 2
    assert harness.read_bytes("buffer", 2, offset=int(f7["bytesOffset"])) == raw_crc


def test_encode_message_multi_cycle_chunking_and_retrigger(harness: LProtoHarness) -> None:
    """Verify fieldsPerCycle = 2 chunks 6 fields across multiple OB1 scans without blocking."""
    for i in range(6):
        harness.set_field(f"fields[{i}]", field_number=i + 1, field_type=FIELD_UINT64, uint64_value=100 + i)

    # Scan 1: encodes first 2 fields -> remains busy
    harness.call_fc(
        BLOCK_ENCODE_MESSAGE,
        {
            "encodeMsg.execute": True,
            "encodeMsg.fieldCount": IecValue(6, "DINT"),
            "encodeMsg.includeDefaults": False,
            "encodeMsg.fieldsPerCycle": IecValue(2, "DINT"),
        },
        cycles=1,
    )
    assert harness.plc.read(harness.tag("encodeMsg.busy")) is True
    assert harness.plc.read(harness.tag("encodeMsg.done")) is False

    # Scan 2: encodes next 2 fields -> still busy
    harness.plc.run_cycles(1)
    assert harness.plc.read(harness.tag("encodeMsg.busy")) is True
    assert harness.plc.read(harness.tag("encodeMsg.done")) is False

    # Scan 3: finishes final 2 fields -> done!
    harness.plc.run_cycles(1)
    assert harness.plc.read(harness.tag("encodeMsg.done")) is True
    assert harness.plc.read(harness.tag("encodeMsg.busy")) is False
    assert harness.plc.read(harness.tag("encodeMsg.status")) == STATUS_OK

    # Drop execute -> clears done & returns to STATUS_NO_CALL (16#7000)
    harness.call_fc(BLOCK_ENCODE_MESSAGE, {"encodeMsg.execute": False}, cycles=1)
    assert harness.plc.read(harness.tag("encodeMsg.done")) is False
    assert harness.plc.read(harness.tag("encodeMsg.status")) == STATUS_NO_CALL


def test_message_parameter_error_and_diagnostics(harness: LProtoHarness) -> None:
    # fieldCount = 0 -> ERR_INVALID_PARAM (16#8200)
    harness.call_fc(
        BLOCK_ENCODE_MESSAGE,
        {
            "encodeMsg.execute": True,
            "encodeMsg.fieldCount": IecValue(0, "DINT"),
            "encodeMsg.fieldsPerCycle": IecValue(16, "DINT"),
        },
        cycles=1,
    )
    assert harness.plc.read(harness.tag("encodeMsg.error")) is True
    assert harness.plc.read(harness.tag("encodeMsg.status")) == ERR_INVALID_PARAM
    assert harness.plc.read(harness.tag("encodeMsg.diagnostics.status")) == ERR_INVALID_PARAM

    # Decode negative messageLength -> ERR_INVALID_PARAM (16#8200)
    harness.call_fc(
        BLOCK_DECODE_MESSAGE,
        {
            "decodeMsg.execute": True,
            "decodeMsg.startOffset": IecValue(0, "DINT"),
            "decodeMsg.messageLength": IecValue(-5, "DINT"),
            "decodeMsg.fieldCount": IecValue(1, "DINT"),
            "decodeMsg.fieldsPerCycle": IecValue(16, "DINT"),
        },
        cycles=1,
    )
    assert harness.plc.read(harness.tag("decodeMsg.error")) is True
    assert harness.plc.read(harness.tag("decodeMsg.status")) == ERR_INVALID_PARAM
    assert harness.plc.read(harness.tag("decodeMsg.diagnostics.status")) == ERR_INVALID_PARAM


def test_decode_empty_message_resets_fields(harness: LProtoHarness) -> None:
    # Pre-populate stale values to confirm empty wire message (length=0) resets them
    harness.set_field(
        "fields[0]",
        field_number=1,
        field_type=FIELD_STRING,
        is_present=True,
        string_value="STALE",
    )
    harness.call_fc(
        BLOCK_DECODE_MESSAGE,
        {
            "decodeMsg.execute": True,
            "decodeMsg.startOffset": IecValue(0, "DINT"),
            "decodeMsg.messageLength": IecValue(0, "DINT"),
            "decodeMsg.fieldCount": IecValue(1, "DINT"),
            "decodeMsg.fieldsPerCycle": IecValue(16, "DINT"),
        },
        cycles=1,
    )
    assert harness.plc.read(harness.tag("decodeMsg.done")) is True
    assert harness.plc.read(harness.tag("decodeMsg.status")) == STATUS_OK
    assert harness.plc.read(harness.tag("decodeMsg.decodedFieldCount")) == 0
    f0 = harness.read_field("fields[0]")
    assert f0["isPresent"] is False
    assert f0["stringValue"] == ""


# ===========================================================================
# 8. ExampleTelemetryCodec End-to-End Nested Sub-Message Integration Test
# ===========================================================================

def test_example_telemetry_codec_nested_roundtrip(harness: LProtoHarness) -> None:
    """Full bottom-up encode + zero-copy top-down nested sub-message round-trip."""
    expected_child = (
        py_tag(1, WIRE_I32) + py_encode_f32(23.5)
        + py_tag(2, WIRE_VARINT) + py_encode_varint(1)
        + py_tag(3, WIRE_VARINT) + py_encode_varint(py_zigzag(-42))
    )
    expected_parent = (
        py_tag(1, WIRE_VARINT) + py_encode_varint(1_735_120_000)
        + py_tag(2, WIRE_LEN) + py_encode_len_delimited(b"LINE-01")
        + py_tag(3, WIRE_LEN) + py_encode_len_delimited(expected_child)
        + py_tag(4, WIRE_LEN) + py_encode_len_delimited(bytes([0xA5, 0x5A]))
    )

    harness.call_fc(
        BLOCK_TELEMETRY_EXAMPLE,
        {
            "telemetry.execute": True,
            "telemetry.timestampMs": IecValue(1_735_120_000, "ULINT"),
            "telemetry.stationId": "LINE-01",
            "telemetry.temperatureC": 23.5,
            "telemetry.isSensorValid": True,
            "telemetry.deltaCounts": IecValue(-42, "LINT"),
        },
        cycles=12,
    )

    assert harness.plc.read(harness.tag("telemetry.done")) is True
    assert harness.plc.read(harness.tag("telemetry.busy")) is False
    assert harness.plc.read(harness.tag("telemetry.error")) is False
    assert harness.plc.read(harness.tag("telemetry.status")) == STATUS_OK
    assert harness.plc.read(harness.tag("telemetry.encodedLength")) == len(expected_parent)
    assert harness.plc.read(harness.tag("telemetry.decodedTimestamp")) == 1_735_120_000
    assert harness.plc.read(harness.tag("telemetry.decodedStation")) == "LINE-01"
    assert harness.plc.read(harness.tag("telemetry.decodedTempC")) == approx(23.5, abs=1e-4)
    assert harness.plc.read(harness.tag("telemetry.decodedSensorOk")) is True
    assert harness.plc.read(harness.tag("telemetry.decodedDelta")) == -42
    assert harness.plc.read(harness.tag("telemetry.hasReading")) is True

    # Ensure harness returns cleanly to idle when deselected
    harness.call_fc(BLOCK_NONE, {"telemetry.execute": False}, cycles=1)
    assert harness.plc.read(harness.tag("telemetry.status")) == STATUS_NO_CALL
