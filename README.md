<p align="center">
  <img src="docs/assets/logo.png" alt="simatic-protobuf (LProto) logo" width="160" />
</p>

<h1 align="center">simatic-protobuf (<code>LProto</code>)</h1>

<p align="center">
  Deterministic <strong>Protocol Buffers (proto3)</strong> encoder and decoder library in SCL for <strong>Siemens SIMATIC S7-1500</strong> PLCs.
</p>

<p align="center">
  <a href="https://github.com/LasseHedeby/simatic-protobuf/releases/latest"><img src="https://img.shields.io/github/v/release/LasseHedeby/simatic-protobuf?label=Release&color=009999" alt="Release" /></a>
  <a href="https://lassehedeby.github.io/simatic-protobuf/getting-started"><img src="https://img.shields.io/badge/Platform-Siemens%20SIMATIC%20S7--1500-009999?logo=siemens&logoColor=white" alt="Platform: Siemens SIMATIC S7-1500" /></a>
  <a href="src/LProto"><img src="https://img.shields.io/badge/Language-SCL%20(IEC%2061131--3)-007d87" alt="Language: SCL" /></a>
  <a href="https://github.com/LasseHedeby/simatic-protobuf/actions/workflows/lint.yml"><img src="https://github.com/LasseHedeby/simatic-protobuf/actions/workflows/lint.yml/badge.svg" alt="SIMATIC SCL Style & Compliance" /></a>
  <a href="https://lassehedeby.github.io/simatic-protobuf/"><img src="https://github.com/LasseHedeby/simatic-protobuf/actions/workflows/docs.yml/badge.svg" alt="Docs" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT" /></a>
</p>

---

> [!WARNING]
> **Prototype / Proof of Concept (`v0.1.x`):** This library is an early prototype and is **not ready for production deployment**. Interfaces, wire-handling behavior, and error codes may change, and it has not been qualified for live industrial or safety-relevant environments. Thoroughly test in PLCSIM / bench hardware before any operational use.

Designed without `Variant` formal parameters, recursion, dynamic memory allocation, or legacy marker memory (`%M`), and engineered to comply with the official **Siemens PLC Programming Style Guide V2.1.0** (`81318674`) and the author's [**SIMATIC PLC Clean Code Guidelines V1.1**](https://github.com/LasseHedeby/siemens-simatic-agentic-skills/blob/main/docs/Clean-Code.md) (`CC001`–`CC032`).

---

## Key Features

- **Proto3 Wire-Format Encoder & Decoder:** Supports `int32`/`int64`/`enum`, `uint32`/`uint64`, ZigZag `sint32`/`sint64`, `bool`, little-endian IEEE 754 `float` (`Real`) and `double` (`LReal`), `string` (`String[64]`), raw `bytes`, and **embedded sub-messages**.
- **PLCopen Single-Shot Asynchronous FBs:** `LProto_EncodeMessage` and `LProto_DecodeMessage` implement standard `execute` → `done`/`busy`/`error`/`status`/`diagnostics` interfaces with single-scan completion for small messages (`fieldCount <= fieldsPerCycle`, per `CC030`) and bounded `fieldsPerCycle` chunking for large messages to protect OB1 cycle time.
- **Zero-Copy Embedded Sub-Message Decoding:** `LProto_DecodeMessage` accepts `startOffset` and `messageLength`, allowing nested sub-messages to be decoded directly from the parent RX buffer without copying or recursion.
- **Forward-Compatible Decoding:** Unknown wire fields (wire types `0`, `1`, `2`, `5`) are skipped safely when `allowUnknownFields := TRUE` (or rejected with `16#8406` in strict mode).
- **Composable Pure Primitives:** Every wire-format helper (`LProto_EncodeVarint`, `LProto_DecodeVarint`, `LProto_EncodeFixed32`, etc.) is a pure `FC` that can also be called directly from schema-specific FBs when zero union-struct overhead is preferred.
- **Defensive Real-Time SCL:** `LOWER_BOUND`/`UPPER_BOUND` guards on every `ARRAY[*]` access, `MAX_VARINT_BYTES` loop guards, 10th-byte varint overflow checks, IEEE 754 bit-pattern zero checks, unconditional `R_TRIG` calls, and atomic pointer rollback on errors.

---

## Repository Structure

```text
simatic-protobuf/
├── docs/                  # Single-source Markdown + SVG schematics (Docusaurus + PDF manual + TIA Shift+F1)
├── website/               # Docusaurus v3 site configuration (deployed to GitHub Pages)
├── src/LProto/
│   ├── 01_Types/          # LProto_typeDiagnostics.udt, LProto_typeField.udt
│   ├── 02_Encoder/        # Pure encoder FCs + LProto_EncodeMessage FB
│   └── 03_Decoder/        # Pure decoder FCs + LProto_DecodeMessage FB
├── examples/
│   ├── telemetry.proto            # Sample proto3 schema with nested sub-message & bytes
│   └── ExampleTelemetryCodec.scl  # Standalone TIA Portal round-trip demo FB
├── tests/
│   ├── harness/                   # Disposable TIA Portal SCL/DB harness for TiaUnitTest
│   ├── build_vsmc.py              # Automated Openness VSMC builder (topological import order)
│   ├── test_lproto_smoke.tiaut.yaml # Declarative YAML smoke suite (tiaut run)
│   └── test_lproto_unit.py        # Full pytest-tiaut unit & integration test suite
├── tools/
│   ├── check_scl_style.py     # Automated SIMATIC SCL compliance linter (run in CI)
│   ├── generate_docs.py       # Extracts API reference Markdown & SVG schematics from .scl/.udt
│   └── build_release_docs.py  # Builds Offline Manual PDF + TIA Shift+F1 UserDoc ZIP
├── CHANGELOG.md
├── CONTRIBUTING.md
└── LICENSE                # MIT License
```

---

## Documentation

- **Online Documentation (GitHub Pages):** https://lassehedeby.github.io/simatic-protobuf/
- **Offline Engineering Manual & TIA Portal `Shift+F1` Help:** Every tagged [GitHub Release](https://github.com/LasseHedeby/simatic-protobuf/releases) ships:
  - `LProto_vX.Y.Z_Sources.zip` — TIA Portal import-ready `.udt`/`.scl` sources & example
  - `LProto_vX.Y.Z_Manual.pdf` — Complete offline engineering manual
  - `LProto_vX.Y.Z_TIA_UserDoc.zip` — Pre-structured `UserFiles/UserDocumentation/en-US/` bundle for native **`Shift+F1`** block help inside TIA Portal

---

## Supported Proto3 Types

| `fieldType` | Protobuf Types | Wire Type | `LProto_typeField` Member(s) | Notes |
| :---: | :--- | :---: | :--- | :--- |
| `1` | `int32`, `int64`, `enum` | `0` (Varint) | `int64Value : LInt` | Two's-complement 64-bit varint |
| `2` | `uint32`, `uint64` | `0` (Varint) | `uint64Value : ULInt` | Unsigned 64-bit varint |
| `3` | `sint32`, `sint64` | `0` (Varint) | `int64Value : LInt` | ZigZag encoded via `LProto_ConvertZigZag` / `LProto_ConvertUnZigZag` |
| `4` | `bool` | `0` (Varint) | `boolValue : Bool` | `0` (`FALSE`) or `1` (`TRUE`) |
| `5` | `float` | `5` (I32) | `realValue : Real` | Little-endian IEEE 754 via `REAL_TO_DWORD` / `DWORD_TO_REAL` + slice `%B0..%B3` |
| `6` | `double` | `1` (I64) | `lrealValue : LReal` | Little-endian IEEE 754 via `LREAL_TO_LWORD` / `LWORD_TO_LREAL` + slice `%B0..%B7` |
| `7` | `string` | `2` (LEN) | `stringValue : String[64]` | Bounded 7-bit ASCII / UTF-8 subset (`PLC-AL004`) |
| `8` | `bytes` | `2` (LEN) | `bytesOffset`, `bytesLength` | Slice in `payloadBuffer` (encode) or `buffer` (decode) |
| `9` | Embedded `message` | `2` (LEN) | `bytesOffset`, `bytesLength`, `isPresent` | Bottom-up encode / zero-copy top-down decode |

---

## Importing Into TIA Portal (S7-1500)

1. Open your S7-1500 project in **TIA Portal** (recommended settings: **Optimized block access**, **IEC check enabled**, **Automatic ENO evaluation**, **English (United States)** editing language).
2. Under **External source files**, add the source files in dependency order:
   1. `src/LProto/01_Types/*.udt` → right-click → **Generate blocks from source**.
   2. `src/LProto/02_Encoder/*.scl` (generate `LProto_ConvertZigZag`, `LProto_EncodeVarint`, `LProto_EncodeFixed32`, `LProto_EncodeFixed64`, `LProto_EncodeString`, `LProto_EncodeBytes`, then `LProto_EncodeField`, then `LProto_EncodeMessage`).
   3. `src/LProto/03_Decoder/*.scl` (generate `LProto_ConvertUnZigZag`, `LProto_DecodeVarint`, `LProto_DecodeFixed32`, `LProto_DecodeFixed64`, `LProto_DecodeBytes`, `LProto_DecodeString`, `LProto_SkipUnknownField`, `LProto_FindFieldIndex`, then `LProto_DecodeField`, then `LProto_DecodeMessage`).
3. *(Optional)* Import `examples/ExampleTelemetryCodec.scl` to test a full nested encode + decode round-trip in PLCSIM / PLCSIM Advanced.
4. *(Optional)* Run automated unit tests against S7-PLCSIM Advanced V8.0+ with [**TiaUnitTest**](https://github.com/LasseHedeby/TiaUnitTest) — see [`tests/README.md`](tests/README.md).

---

## Quick Usage Example (Nested Sub-Message)

See [`examples/telemetry.proto`](examples/telemetry.proto) and [`examples/ExampleTelemetryCodec.scl`](examples/ExampleTelemetryCodec.scl) for a complete runnable FB.

### Bottom-Up Encoding
1. Encode the inner `SensorReading` message into `#statChildBuffer` using `#instChildEncoder` → produces `#statChildLength`.
2. Reference that slice from the parent `TelemetryEnvelope` descriptor table:
   ```scl
   #statParentFields[#IDX_READING].fieldNumber := #TAG_READING;
   #statParentFields[#IDX_READING].fieldType := #FIELD_MESSAGE;
   #statParentFields[#IDX_READING].isPresent := TRUE;
   #statParentFields[#IDX_READING].bytesOffset := #ZERO_OFFSET;
   #statParentFields[#IDX_READING].bytesLength := #statChildLength;
   ```
3. Run `#instParentEncoder` with `payloadBuffer := #statChildBuffer` and `buffer := #statTxBuffer`.

### Top-Down Zero-Copy Decoding
1. Run `#instParentDecoder` on `#statRxBuffer` (`startOffset := 0`, `messageLength := #rxLength`).
2. If `#statDecodedParent[#IDX_READING].isPresent` is `TRUE`, run `#instChildDecoder` directly on the **same `#statRxBuffer`** with:
   ```scl
   #instChildDecoder(execute := #decodeChildTrigger,
                     startOffset := #statDecodedParent[#IDX_READING].bytesOffset,
                     messageLength := #statDecodedParent[#IDX_READING].bytesLength,
                     fieldCount := #CHILD_FIELD_COUNT,
                     allowUnknownFields := TRUE,
                     buffer := #statRxBuffer,
                     fields := #statDecodedChild);
   ```

---

## Standardized Status Codes (`PLC-DA014`)

| Status (`Word`) | Category | Meaning |
| :--- | :--- | :--- |
| `16#0000` | Success | Command finished without warnings or errors |
| `16#7000` | Idle | No command active |
| `16#7001` | Busy | First call after rising edge on `execute` |
| `16#7002` | Busy | Follow-up cyclic call during execution |
| `16#8200` | Parameter Error | Invalid `fieldCount`, `fieldsPerCycle`, `startOffset`, or `messageLength` |
| `16#8202` | Parameter Error | Invalid Protobuf field number (`< 1`, `> 536870911`, or reserved `19000..19999`) |
| `16#8203` | Parameter Error | Unsupported `fieldType` value in `LProto_typeField` |
| `16#8204` | Parameter Error | Destination TX `buffer` overflow |
| `16#8205` | Parameter Error | Negative `bytesLength` in `LProto_typeField` |
| `16#8206` | Parameter Error | `bytesOffset`/`bytesLength` out of `payloadBuffer` bounds |
| `16#8401` | Wire Data Error | Truncated RX message (unexpected end of buffer) |
| `16#8402` | Wire Data Error | Wire type on stream does not match schema `fieldType` |
| `16#8403` | Wire Data Error | Unsupported wire type (`3`, `4` deprecated groups, or invalid `6`, `7`) |
| `16#8404` | Wire Data Error | Incoming string exceeds `String[64]` capacity |
| `16#8405` | Wire Data Error | Malformed varint (> 64-bit value on 10th byte) |
| `16#8406` | Wire Data Error | Unknown field encountered while `allowUnknownFields = FALSE` |
| `16#8407` | Wire Data Error | Invalid decoded wire tag / field number |
| `16#8600` | Internal Error | Undefined state-machine step |
| `16#8601` | Internal Error | Varint encoder loop guard exceeded |

---

## Engineering Notes & Limitations

- **Strings:** S7 `String[64]` maps directly to UTF-8 for 7-bit ASCII characters (`0x00`–`0x7F`). Multi-byte UTF-8 transcoding is not included in `v0.1.0`.
- **Untrusted Floats:** When decoding `float` / `double` values from untrusted networks, validate `realValue`/`lrealValue` with `IS_VALID` before downstream arithmetic to guard against IEEE 754 `NaN` or `±Inf`.
- **Repeated Fields:** Scalar fields repeated on the wire follow proto3's "last value wins" semantics. Packed repeated arrays are planned for a future release.
- **Named Value Data Types (`nvt*`):** `v0.1.x` uses `USInt`/`UInt` constants for broad TIA Portal compatibility (V16+). On TIA Portal V19+ Software Units, `FIELD_*` and `STEP_*` constants can optionally be migrated to `LProto_nvtFieldType` / `LProto_nvtEncodeStep` (`PLC-DA019`).

---

## License

Released under the [MIT License](LICENSE).

*Siemens, SIMATIC, S7-1200, S7-1500, STEP 7, TIA Portal, and WinCC Unified are registered trademarks of Siemens AG. This repository is an independent engineering project and is not affiliated with, endorsed by, or sponsored by Siemens AG.*