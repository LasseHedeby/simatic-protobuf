"""Shared fixtures, harness helpers, and pure-Python proto3 golden vectors for LProto tests."""

from __future__ import annotations

import os
import struct
from pathlib import Path
from typing import Any

import pytest
from tiaut import IecValue

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_VSMC = Path(
    os.environ.get(
        "TIAUT_VSMC",
        str(Path(__file__).resolve().parent / "artifacts" / "lproto_test.vsmc.zip"),
    )
)

DB = '"LProtoTestControl"'

# Block IDs matching LProtoTestHarness.scl VAR CONSTANT declarations
BLOCK_NONE = 0
BLOCK_ZIGZAG = 1
BLOCK_UNZIGZAG = 2
BLOCK_ENCODE_VARINT = 3
BLOCK_DECODE_VARINT = 4
BLOCK_ENCODE_FIXED32 = 5
BLOCK_DECODE_FIXED32 = 6
BLOCK_ENCODE_FIXED64 = 7
BLOCK_DECODE_FIXED64 = 8
BLOCK_ENCODE_STRING = 9
BLOCK_DECODE_STRING = 10
BLOCK_ENCODE_BYTES = 11
BLOCK_DECODE_BYTES = 12
BLOCK_SKIP_UNKNOWN = 13
BLOCK_FIND_FIELD = 14
BLOCK_ENCODE_FIELD = 15
BLOCK_DECODE_FIELD = 16
BLOCK_ENCODE_MESSAGE = 17
BLOCK_DECODE_MESSAGE = 18
BLOCK_TELEMETRY_EXAMPLE = 19

# Proto3 fieldType constants (LProto_typeField.fieldType)
FIELD_INT64 = 1
FIELD_UINT64 = 2
FIELD_SINT64 = 3
FIELD_BOOL = 4
FIELD_FLOAT = 5
FIELD_DOUBLE = 6
FIELD_STRING = 7
FIELD_BYTES = 8
FIELD_MESSAGE = 9

# Proto3 wire types
WIRE_VARINT = 0
WIRE_I64 = 1
WIRE_LEN = 2
WIRE_I32 = 5

# Standardized PLC-DA014 status codes
STATUS_OK = 0x0000
STATUS_NO_CALL = 0x7000
STATUS_FIRST_CALL = 0x7001
STATUS_SUBSEQUENT = 0x7002
ERR_INVALID_PARAM = 0x8200
ERR_INVALID_FIELD_NUM = 0x8202
ERR_INVALID_FIELD_TYPE = 0x8203
ERR_BUFFER_OVERFLOW = 0x8204
ERR_INVALID_BYTES_LEN = 0x8205
ERR_SOURCE_BOUNDS = 0x8206
ERR_TRUNCATED_MESSAGE = 0x8401
ERR_WIRE_TYPE_MISMATCH = 0x8402
ERR_UNSUPPORTED_WIRE = 0x8403
ERR_STRING_TOO_LONG = 0x8404
ERR_MALFORMED_VARINT = 0x8405
ERR_UNKNOWN_FIELD = 0x8406
ERR_INVALID_TAG = 0x8407


# ---------------------------------------------------------------------------
# Pure-Python Proto3 wire-format golden helpers (independent reference oracle)
# ---------------------------------------------------------------------------

def py_zigzag(value: int) -> int:
    """Reference 64-bit Protobuf ZigZag encoding."""
    return ((value << 1) ^ (value >> 63)) & 0xFFFF_FFFF_FFFF_FFFF


def py_unzigzag(raw_bits: int) -> int:
    """Reference 64-bit Protobuf ZigZag decoding."""
    raw = raw_bits & 0xFFFF_FFFF_FFFF_FFFF
    return (raw >> 1) ^ -(raw & 1)


def py_encode_varint(unsigned_val: int) -> bytes:
    """Reference 64-bit Base-128 unsigned varint encoding."""
    val = unsigned_val & 0xFFFF_FFFF_FFFF_FFFF
    out = bytearray()
    while True:
        byte = val & 0x7F
        val >>= 7
        if val:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def py_tag(field_number: int, wire_type: int) -> bytes:
    return py_encode_varint((field_number << 3) | wire_type)


def py_encode_f32(value: float) -> bytes:
    return struct.pack("<f", value)


def py_encode_f64(value: float) -> bytes:
    return struct.pack("<d", value)


def py_encode_len_delimited(payload: bytes) -> bytes:
    return py_encode_varint(len(payload)) + payload


def float_to_u32(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", value))[0]


def double_to_u64(value: float) -> int:
    return struct.unpack("<Q", struct.pack("<d", value))[0]


# ---------------------------------------------------------------------------
# High-level LProtoTestControl helper wrapping TiaUnitTest's PlcSession
# ---------------------------------------------------------------------------

class LProtoHarness:
    """Typed helper for driving LProtoTestControl / LProtoTestHarness over TiaUnitTest."""

    def __init__(self, plc: Any) -> None:
        self.plc = plc

    def tag(self, member: str) -> str:
        return f"{DB}.{member}"

    def write_bytes(self, buf_name: str, data: bytes | bytearray | list[int], offset: int = 0) -> None:
        writes = {
            self.tag(f"{buf_name}[{offset + i}]"): IecValue(int(b) & 0xFF, "BYTE")
            for i, b in enumerate(data)
        }
        if writes:
            self.plc.write(writes)

    def read_bytes(self, buf_name: str, length: int, offset: int = 0) -> bytes:
        if length <= 0:
            return b""
        tags = [self.tag(f"{buf_name}[{offset + i}]") for i in range(length)]
        vals = self.plc.read_many(tags)
        return bytes(int(vals[t]) & 0xFF for t in tags)

    def call_fc(self, block_id: int, writes: dict[str, Any] | None = None, cycles: int = 1) -> None:
        payload: dict[str, Any] = {self.tag("activeBlockId"): IecValue(block_id, "UINT")}
        if writes:
            for key, val in writes.items():
                payload[self.tag(key)] = val
        self.plc.execute_step(writes=payload, cycles=cycles)

    def set_field(
        self,
        target: str,
        *,
        field_number: int,
        field_type: int,
        is_present: bool = False,
        int64_value: int = 0,
        uint64_value: int = 0,
        bool_value: bool = False,
        real_value: float = 0.0,
        lreal_value: float = 0.0,
        string_value: str = "",
        bytes_offset: int = 0,
        bytes_length: int = 0,
    ) -> None:
        """Write all members of an LProto_typeField (e.g. 'singleField' or 'fields[0]')."""
        self.plc.write(
            {
                self.tag(f"{target}.fieldNumber"): IecValue(field_number, "DINT"),
                self.tag(f"{target}.fieldType"): IecValue(field_type, "USINT"),
                self.tag(f"{target}.isPresent"): bool(is_present),
                self.tag(f"{target}.int64Value"): IecValue(int64_value, "LINT"),
                self.tag(f"{target}.uint64Value"): IecValue(uint64_value, "ULINT"),
                self.tag(f"{target}.boolValue"): bool(bool_value),
                self.tag(f"{target}.realValue"): float(real_value),
                self.tag(f"{target}.lrealValue"): float(lreal_value),
                self.tag(f"{target}.stringValue"): str(string_value),
                self.tag(f"{target}.bytesOffset"): IecValue(bytes_offset, "DINT"),
                self.tag(f"{target}.bytesLength"): IecValue(bytes_length, "DINT"),
            }
        )

    def read_field(self, target: str) -> dict[str, Any]:
        members = (
            "fieldNumber",
            "fieldType",
            "isPresent",
            "int64Value",
            "uint64Value",
            "boolValue",
            "realValue",
            "lrealValue",
            "stringValue",
            "bytesOffset",
            "bytesLength",
        )
        tags = {m: self.tag(f"{target}.{m}") for m in members}
        raw = self.plc.read_many(list(tags.values()))
        return {m: raw[t] for m, t in tags.items()}


@pytest.fixture
def harness(plc: Any) -> LProtoHarness:
    return LProtoHarness(plc)
