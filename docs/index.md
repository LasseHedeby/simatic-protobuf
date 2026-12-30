# simatic-protobuf (`LProto`)

A deterministic, TIA Portal-native **Protocol Buffers (proto3)** encoder and decoder library in Structured Control Language (SCL) for **Siemens SIMATIC S7-1500** PLCs.

---

## Why `LProto`?

Industrial S7-1500 controllers increasingly exchange structured telemetry and commands with edge gateways, cloud brokers, and microservices over TCP/TLS, MQTT, or UDP where **Protocol Buffers (proto3)** is preferred over JSON for compact wire size and schema stability.

`LProto` implements proto3 serialization and deserialization **natively in IEC 61131-3 SCL** without violating real-time PLC engineering constraints:

- **Zero `Variant` formal parameters** (`PLC-PE004`) — uses strongly typed `LProto_typeField` UDT arrays passed via `InOut` (`PLC-PE003`, `PLC-AL003`).
- **Zero recursion and zero dynamic allocation** — embedded sub-messages encode bottom-up via `payloadBuffer` and decode top-down with **zero-copy** `startOffset`/`messageLength` slicing.
- **Low-latency & bounded OB1 cycle time** — `LProto_EncodeMessage` and `LProto_DecodeMessage` follow the PLCopen single-shot `execute` pattern (`PLC-DA012`), complete small messages (`fieldCount <= fieldsPerCycle`) in a **single PLC scan** via guarded sequential `IF ... THEN` transitions (`CC030`), and chunk larger messages via `fieldsPerCycle`.
- **Forward-compatible decoding** — unrecognized wire fields from newer schemas can be skipped safely (`allowUnknownFields := TRUE`).
- **Standards-compliant** — passes automated `SAT`-gate checks against the official **Siemens PLC Programming Style Guide V2.1.0** (`81318674`) and the author's [**SIMATIC PLC Clean Code Guidelines V1.1**](https://github.com/LasseHedeby/siemens-simatic-agentic-skills/blob/main/docs/Clean-Code.md) (`CC001`–`CC032`).

---

## Architecture

```mermaid
flowchart LR
  subgraph Caller["Caller FB / Application"]
    S["fields: Array[*] OF LProto_typeField"]
    P["payloadBuffer: Array[*] OF Byte"]
    B["buffer: Array[*] OF Byte"]
  end

  subgraph Encoder["02_Encoder"]
    EM["LProto_EncodeMessage (FB)"]
    EF["LProto_EncodeField (FC)"]
    EP["Pure Primitives: Varint / ZigZag / Fixed32 / Fixed64 / String / Bytes"]
    EM --> EF --> EP
  end

  subgraph Decoder["03_Decoder"]
    DM["LProto_DecodeMessage (FB)"]
    DF["LProto_DecodeField (FC)"]
    DP["Pure Primitives: Varint / UnZigZag / Fixed32 / Fixed64 / String / Bytes / Skip / Find"]
    DM --> DF --> DP
  end

  S --> EM
  P --> EM
  EM --> B
  B --> DM
  DM --> S
```

---

## Documentation Map

- **[Getting Started](getting-started.md)** — TIA Portal project settings, exact import order, and `Shift+F1` help installation.
- **[Wire Format & S7-1500 Internals](guides/wire-format.md)** — Base-128 varints, ZigZag signed integers, IEEE 754 endianness, and `String[64]` handling.
- **[Bytes & Embedded Sub-Messages](guides/embedded-messages.md)** — Bottom-up encoding and zero-copy top-down decoding patterns.
- **[Unit Testing with TiaUnitTest](guides/unit-testing.md)** — Automated PLCSIM Advanced V8.0+ test harness, Openness VSMC build script, YAML smoke suite, and full `pytest` suite.
- **[Telemetry Walkthrough](examples/telemetry-walkthrough.md)** — End-to-end nested round-trip example with verified hex wire vectors.
- **[API Reference](reference/index.md)** — Auto-generated per-block interface, status code, and state-machine documentation.
- **[Status & Error Codes](reference/status-codes.md)** — Full `PLC-DA014` hex status table and `LProto_typeDiagnostics` troubleshooting.
