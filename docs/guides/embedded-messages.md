# Bytes & Embedded Sub-Messages

In Protobuf (proto3), both raw `bytes` (`fieldType = 8`) and embedded sub-messages (`fieldType = 9`) use **Wire Type 2 (`LEN`)**:

```text
[tag varint] [byteLength varint] [byteLength raw payload bytes]
```

To avoid bloating every `LProto_typeField` entry with inline byte arrays and to avoid recursion on the S7-1500 call stack, `LProto` represents `bytes` and embedded messages as **buffer slices** (`bytesOffset` + `bytesLength`).

---

## Bottom-Up Encoding Pattern

Encode child messages **before** their parent, storing child wire bytes in a caller-owned `payloadBuffer`:

```mermaid
sequenceDiagram
  participant Caller as Caller Sequence FB
  participant ChildEnc as instChildEncoder
  participant ParentEnc as instParentEncoder

  Caller->>ChildEnc: Encode SensorReading -> statPayloadBuf[0..]
  ChildEnc-->>Caller: done = TRUE, encodedLength = 9
  Caller->>Caller: Set parent FIELD_MESSAGE (offset=0, length=9, isPresent=TRUE)
  Caller->>ParentEnc: Encode TelemetryEnvelope (payloadBuffer=statPayloadBuf -> statWireBuf)
  ParentEnc-->>Caller: done = TRUE, encodedLength = 24
```

### Key Rules When Encoding
1. **Multiple `bytes` / sub-message fields in one parent:** Place each payload at a non-overlapping slice inside `payloadBuffer` (e.g., child message at `bytesOffset := 0`, raw CRC at `bytesOffset := 120`) and set each field's `bytesOffset` and `bytesLength`.
2. **Proto3 empty embedded sub-message presence:**
   - If `fieldType = 9` (`FIELD_MESSAGE`), `bytesLength = 0`, and `isPresent = TRUE`, `LProto_EncodeField` emits `[tag][0x00]` (an explicitly present empty message).
   - If `bytesLength = 0` and `isPresent = FALSE` (and `includeDefaults = FALSE`), the field is omitted on the wire.
3. **No `bytes`/sub-message fields in a message?** Pass any 1-byte dummy array (`Array[0..0] OF Byte`) to `payloadBuffer`; it is never indexed unless a `FIELD_BYTES` or `FIELD_MESSAGE` entry is encoded.

---

## Top-Down Zero-Copy Decoding Pattern

Decoding works in reverse order—**parent first, then child**—directly inside the **same RX wire buffer** without copying a single byte:

```mermaid
sequenceDiagram
  participant Caller as Caller Sequence FB
  participant ParentDec as instParentDecoder
  participant ChildDec as instChildDecoder

  Caller->>ParentDec: Decode statWireBuf (startOffset=0, messageLength=24)
  ParentDec-->>Caller: done = TRUE, reading.isPresent=TRUE (offset=11, length=9)
  Caller->>ChildDec: Decode statWireBuf (startOffset=11, messageLength=9)
  ChildDec-->>Caller: done = TRUE (temperature_c, is_valid, delta_counts populated)
```

### Key Rules When Decoding
1. Always check `parentFields[idx].isPresent` before decoding an optional embedded sub-message.
2. Pass `startOffset := parentFields[idx].bytesOffset` and `messageLength := parentFields[idx].bytesLength` to `LProto_DecodeMessage` with the **same `buffer`**.
3. **Arbitrary nesting depth (3+ levels):** Repeat the exact same slice-offset pattern for grandchild messages—zero recursion, bounded memory, deterministic scan time.
4. **Raw `bytes` fields (`fieldType = 8`):** Read the raw bytes directly from `buffer[field.bytesOffset .. field.bytesOffset + field.bytesLength - 1]` after validating `field.isPresent` and `field.bytesLength > 0`.
