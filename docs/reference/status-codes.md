# Status & Error Codes (`PLC-DA014`)

All `LProto` blocks follow the Siemens PLC Programming Style Guide V2.1.0 standardized `Word` status code ranges (`PLC-DA014`) and report extended error context through [`LProto_typeDiagnostics`](types/LProto_typeDiagnostics.md) (`PLC-DA015`).

---

## Complete Status Table

| Status (`Word`) | Constant | Category | Cause & Resolution |
| :---: | :--- | :--- | :--- |
| `16#0000` | `STATUS_OK` / `STATUS_EXECUTION_OK` | Success | Execution completed with no warnings or errors. |
| `16#7000` | `STATUS_NO_CALL` | Idle | No command active; waiting for rising edge on `execute`. |
| `16#7001` | `STATUS_FIRST_CALL` | Active | First scan after rising edge on `execute`; inputs latched and diagnostics cleared. |
| `16#7002` | `STATUS_SUBSEQUENT_CALL` | Active | Follow-up cyclic call while batch encoding/decoding continues. |
| `16#8200` | `ERR_INVALID_PARAMETER` | Parameterization | Check `fieldCount` (must fit `fields` bounds), `fieldsPerCycle >= 1`, `startOffset`, and `messageLength`. |
| `16#8202` | `ERR_INVALID_FIELD_NUM` | Parameterization | `fieldNumber` is `< 1`, `> 536870911`, or in Protobuf's reserved range `19000..19999`. |
| `16#8203` | `ERR_INVALID_FIELD_TYPE` | Parameterization | `fieldType` is not in `1..9`. |
| `16#8204` | `ERR_BUFFER_OVERFLOW` | Parameterization | Destination TX `buffer` is too small for the encoded message; increase `buffer` size. |
| `16#8205` | `ERR_INVALID_BYTES_LEN` | Parameterization | `bytesLength < 0` on a `FIELD_BYTES` (`8`) or `FIELD_MESSAGE` (`9`) descriptor. |
| `16#8206` | `ERR_SOURCE_BOUNDS` | Parameterization | `bytesOffset` + `bytesLength` exceeds `payloadBuffer` array bounds. |
| `16#8401` | `ERR_TRUNCATED_MESSAGE` | Wire Data | Incoming RX buffer ended unexpectedly before a varint, fixed32/64, string, or bytes payload finished. |
| `16#8402` | `ERR_WIRE_TYPE_MISMATCH` | Wire Data | Wire type on RX stream disagrees with expected `fieldType` in `fields` schema table. |
| `16#8403` | `ERR_UNSUPPORTED_WIRE` | Wire Data | Encountered deprecated proto2 group wire type (`3`, `4`) or invalid wire type (`6`, `7`). |
| `16#8404` | `ERR_STRING_TOO_LONG` | Wire Data | Decoded string length exceeds `String[64]` (`64` bytes). |
| `16#8405` | `ERR_MALFORMED_VARINT` | Wire Data | Varint exceeds 64 bits (10th byte has continuation bit set or value `> 1`). |
| `16#8406` | `ERR_UNKNOWN_FIELD` | Wire Data | Unrecognized field tag encountered while `allowUnknownFields := FALSE`. |
| `16#8407` | `ERR_INVALID_TAG` | Wire Data | Decoded wire tag specifies field number `0`, `> 536870911`, or reserved `19000..19999`. |
| `16#8600` | `ERR_UNDEFINED_STATE` | Internal | State machine reached an unexpected step (`CASE ... ELSE`). |
| `16#8601` | `ERR_VARINT_LIMIT` | Internal | Varint encoder loop guard (`MAX_VARINT_BYTES = 10`) exceeded. |

---

## Using `diagnostics` (`LProto_typeDiagnostics`)

When `error = TRUE` on `LProto_EncodeMessage` or `LProto_DecodeMessage`:

1. Read **`diagnostics.status`** for the exact `16#8xxx` error code.
2. Read **`diagnostics.subfunctionStatus`** for the status returned by the underlying `LProto_EncodeField` / `LProto_DecodeField` FC.
3. Read **`diagnostics.stateNumber`** to see which state-machine phase failed:
   - `1000` (`STEP_VALIDATE`): Input parameter or buffer bounds check failed.
   - `1010` (`STEP_RESET_FIELDS`): Schema array bounds failed during reset.
   - `2000` (`STEP_ENCODE_BATCH` / `STEP_DECODE_BATCH`): Field-level wire encoding or decoding error.

`diagnostics` is retained until the next rising edge on `execute` (`PLC-DA012`).
