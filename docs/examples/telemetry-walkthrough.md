# Telemetry Round-Trip Walkthrough

This walkthrough traces [`examples/ExampleTelemetryCodec.scl`](https://github.com/LasseHedeby/simatic-protobuf/blob/main/examples/ExampleTelemetryCodec.scl) encoding and decoding the nested schema in [`examples/telemetry.proto`](https://github.com/LasseHedeby/simatic-protobuf/blob/main/examples/telemetry.proto).

---

## 1. Proto3 Schema (`examples/telemetry.proto`)

```protobuf
syntax = "proto3";

package simatic.lproto.example;

message SensorReading {
  float temperature_c = 1;
  bool is_valid = 2;
  sint64 delta_counts = 3;
}

message TelemetryEnvelope {
  uint64 timestamp_ms = 1;
  string station_id = 2;
  SensorReading reading = 3;
  bytes raw_crc = 4;
}
```

---

## 2. State-Machine Sequence in `ExampleTelemetryCodec`

| Step | Phase | Action |
| ---: | :--- | :--- |
| `0` | `STEP_IDLE` | On rising edge of `execute`, populates child/parent descriptors and decoder schema tables. |
| `1000` | `STEP_ENCODE_CHILD` | Runs `#instChildEncoder` to serialize `SensorReading` into `#statPayloadBuf[0..]`. |
| `1010` | `STEP_ENCODE_PARENT` | Attaches child slice (`offset = 0`, `length = encodedLength`) and 2-byte `raw_crc` (`offset = 120`, `length = 2`); runs `#instParentEncoder` into `#statWireBuf`. |
| `2000` | `STEP_DECODE_PARENT` | Runs `#instParentDecoder` on `#statWireBuf[0 .. encodedLength-1]`. |
| `2010` | `STEP_DECODE_CHILD` | If `reading.isPresent = TRUE`, runs `#instChildDecoder` **zero-copy** on `#statWireBuf` using `reading.bytesOffset` and `reading.bytesLength`. |
| `50000` | `STEP_DONE` | Publishes all decoded outputs (`decodedTimestamp`, `decodedStation`, `decodedTempC`, `decodedSensorOk`, `decodedDelta`, `hasReading`). |

---

## 3. Verified Reference Wire Vector

Use the following concrete inputs to cross-check `ExampleTelemetryCodec` in PLCSIM or against `protoc` / Python / Go:

| Input Parameter | Value |
| :--- | :--- |
| `timestampMs` | `1000` |
| `stationId` | `'ST01'` |
| `temperatureC` | `23.5` |
| `isSensorValid` | `TRUE` |
| `deltaCounts` | `-5` |
| `raw_crc` (fixed in example) | `16#A5, 16#5A` |

### Step 1 — Encoded `SensorReading` (`9` bytes in `#statPayloadBuf[0..8]`)

```text
0D 00 00 BC 41 10 01 18 09
```

| Bytes | Breakdown |
| :--- | :--- |
| `0D` | Field `1`, wire type `5` (`I32`): `(1 << 3) | 5 = 13` (`0x0D`) |
| `00 00 BC 41` | `23.5` as little-endian IEEE 754 `float` (`16#41BC_0000` reversed via `%B0..%B3`) |
| `10 01` | Field `2`, wire type `0` (`VARINT`): `1` (`TRUE`) |
| `18 09` | Field `3`, wire type `0` (`VARINT`): ZigZag(`-5`) = `9` (`0x09`) |

### Step 2 — Encoded `TelemetryEnvelope` (`24` bytes in `#statWireBuf[0..23]`)

```text
08 E8 07 12 04 53 54 30 31 1A 09 0D 00 00 BC 41 10 01 18 09 22 02 A5 5A
```

| Offset | Bytes | Breakdown |
| :---: | :--- | :--- |
| `0..2` | `08 E8 07` | Field `1` (`uint64`): varint `1000` |
| `3..8` | `12 04 53 54 30 31` | Field `2` (`string`, len `4`): `'ST01'` |
| `9..19` | `1A 09 [0D 00 00 BC 41 10 01 18 09]` | Field `3` (`message`, len `9`): child payload at **zero-copy `bytesOffset = 11`**, `bytesLength = 9` |
| `20..23` | `22 02 A5 5A` | Field `4` (`bytes`, len `2`): raw CRC at `bytesOffset = 22`, `bytesLength = 2` |
