# Wire Format & S7-1500 Internals

This guide explains how `LProto` maps the [Protocol Buffers v3 wire specification](https://protobuf.dev/programming-guides/encoding/) onto deterministic S7-1500 SCL instructions.

---

## Field Keys (Tags)

Every field on the wire begins with a Base-128 varint key:

```text
key = (fieldNumber << 3) | wireType
```

- Valid `fieldNumber` range: `1` .. `536870911` (`2^29 - 1`), excluding Google's reserved implementation range `19000` .. `19999`.
- Supported 3-bit `wireType` values:

| Wire Type | Name | Supported `LProto` `fieldType` Codes |
| :---: | :--- | :--- |
| `0` | `VARINT` | `1` (`int64`/`int32`/`enum`), `2` (`uint64`/`uint32`), `3` (`sint64`/`sint32`), `4` (`bool`) |
| `1` | `I64` | `6` (`double` / `LReal`, 8-byte little-endian) |
| `2` | `LEN` | `7` (`string`), `8` (`bytes`), `9` (embedded `message`) |
| `5` | `I32` | `5` (`float` / `Real`, 4-byte little-endian) |

Deprecated proto2 group wire types (`3`, `4`) and invalid wire types (`6`, `7`) are rejected with `16#8403` (`ERR_UNSUPPORTED_WIRE`).

---

## Base-128 Varints & Slice Access (`PLC-PE010`)

A 64-bit integer requires **1 to 10 bytes** in little-endian Base-128 encoding (7 payload bits per byte; bit 7 = continuation flag):

- **Encoding (`LProto_EncodeVarint`):** Uses `LWord` slice access (`#tempWork.%B0`, `#tempByte.%X7`) and logical `SHR(..., N := 7)` inside a `REPEAT` loop bounded by `MAX_VARINT_BYTES := 10` (`CC017`). Negative `int64`/`int32` values are reinterpreted cleanly via `LINT_TO_LWORD` (10-byte two's-complement varint, avoiding signed→unsigned ENO overflow).
- **Decoding (`LProto_DecodeVarint`):** Rejects truncated streams (`16#8401`) and rejects > 64-bit varints on the 10th byte (`16#8405` if continuation bit is still set or payload `> 1`).

---

## ZigZag Signed Mapping (`sint32` / `sint64`)

Proto3 `sint32` and `sint64` map small negative integers to small positive varints (`0 → 0`, `-1 → 1`, `1 → 2`, `-2 → 3`, …):

- Because S7-1500 `SHR` on `LWord` is a **logical** (zero-filling) shift rather than arithmetic, `LProto_ConvertZigZag` branches cleanly on sign (`#value < 0`) and XORs with `16#FFFF_FFFF_FFFF_FFFF` — eliminating overflow across the full `LInt` range (`-2^63` .. `2^63 - 1`).
- `LProto_ConvertUnZigZag` tests `#rawBits.%X0` via slice access to recover the exact signed `LInt`.

---

## Endianness & IEEE 754 Floats (`float` / `double`)

SIMATIC S7-1500 stores multi-byte values natively in **big-endian** order, while Protobuf `I32`/`I64` wire fields are **little-endian**.

- `REAL_TO_DWORD` / `DWORD_TO_REAL` and `LREAL_TO_LWORD` / `LWORD_TO_LREAL` transfer raw IEEE 754 bit patterns under strict IEC check (`PLC-ES006`).
- Reading or writing slices in ascending order (`%B0`, `%B1`, `%B2`, `%B3` / `%B0..%B7`) emits and reconstructs **little-endian** wire order directly with zero manual byte-swapping or bit-masking (`PLC-PE010`).
- Proto3 default checks (`0.0`) compare the IEEE 754 bit pattern against `16#0000_0000` instead of floating-point `=` (`CC018`, `PLC-SE007`).

> **Safety Note on Untrusted Inputs:** When decoding `float` or `double` values from untrusted networks, check `IS_VALID(#field.realValue)` / `IS_VALID(#field.lrealValue)` before using them in PLC arithmetic to guard against wire-level `NaN` or `±Inf`.

---

## Bounded Strings (`String[64]`)

- `LProto_typeField.stringValue` uses an explicit `String[64]` bound (`PLC-AL004`).
- 7-bit ASCII characters (`16#00`–`16#7F`) are valid UTF-8 directly.
- On decode (`LProto_DecodeString`), incoming bytes are copied into a zero-based `Array[0..63] OF Char` and converted via `Chars_TO_Strg` so the S7 string length header is set accurately (skipping `Chars_TO_Strg` when length is `0`, since `Cnt := 0` copies until null/max).

---

## Direct Use of Pure Primitives

If your application encodes a fixed schema with tight RAM limits and you want to avoid the `LProto_typeField` tagged union altogether, you can call the pure FCs (`LProto_EncodeVarint`, `LProto_EncodeFixed32`, `LProto_EncodeString`, `LProto_EncodeBytes`, and their `Decode*` counterparts) directly from a schema-specific FB.
