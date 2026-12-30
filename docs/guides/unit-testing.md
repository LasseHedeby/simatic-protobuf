# Unit Testing with `TiaUnitTest`

`simatic-protobuf` ships a complete hardware-in-the-loop (virtual PLC) unit test suite built for [**TiaUnitTest (`tiaut`)**](https://github.com/LasseHedeby/TiaUnitTest) and **S7-PLCSIM Advanced V8.0+**.

---

## Architecture

To keep all production library blocks in `src/LProto/` strictly free of test hooks or global DB dependencies (`PLC-RU003`, `PLC-RU004`, `CC026`), tests run against a disposable harness under `tests/harness/`:

```mermaid
flowchart LR
  PY["pytest / tiaut run\n(Linux / Windows / CI)"] <== "gRPC + TLS" ==> AGT["TiaUt.Agent.Host.exe\n(PLCSIM Advanced V8.0+)"]
  AGT <--> DB["LProtoTestControl (DB)"]
  DB <--> H["LProtoTestHarness (FB)\ncalled by Main [OB1]"]
  H --> FCs["16 Pure LProto_* FCs"]
  H --> FBs["LProto_EncodeMessage\nLProto_DecodeMessage\nExampleTelemetryCodec"]
```

- **`LProtoTestControl.db`** — Shared 128-byte wire buffer, 64-byte payload buffer, 8-entry `LProto_typeField` table, and per-group I/O structs (~350 tags total for fast PLCSIM tag sync).
- **`LProtoTestHarness.scl`** — Dispatches all 16 pure `FC`s via `activeBlockId` (`CASE ... ELSE`) and calls the 3 multi-instance async `FB`s unconditionally every scan (`CC015`).
- **`InstLProtoTestHarness.db` & `LProtoTestMain.scl`** — Single-instance DB and disposable `Main [OB1]`.

---

## Building the VSMC Snapshot

### Automated (TIA Portal V20/V21 Openness)

With the Windows `TiaUnitTest` Agent started using `--enable-openness --template-dir <dir>` (targeting a **standard non-F** template CPU such as `Empty_S7_1500` with **Support simulation during block compilation** enabled — Siemens Openness prohibits downloading fail-safe F-CPU data, and `--plcsim-interface tcpip` preserves TCP/MQTT/HMI simulation):

```bash
export TIAUT_AGENT="tia-agent.example.local:50051"
export TIAUT_AUTH_TOKEN="<strong-auth-token>"
export TIAUT_TLS_CA="./certs/agent-ca.pem"

python3 tests/build_vsmc.py --template Empty_S7_1500
```

`tests/build_vsmc.py` uploads all 25 `.udt`, `.scl`, and `.db` files in strict topological dependency order and downloads the compiled snapshot to `tests/artifacts/lproto_test.vsmc.zip` (leveraging the Agent's SHA-256 build cache on repeat runs).

### Manual (TIA Portal + `tiaut pack-vsmc`)

Import `src/LProto/*`, `examples/ExampleTelemetryCodec.scl`, and `tests/harness/*` into an S7-1500 project (with **Support simulation during block compilation** enabled), download to PLCSIM Advanced V8.0, power off the instance, and run:

```bash
tiaut pack-vsmc <plcsim_storage_dir> -o tests/artifacts/lproto_test.vsmc.zip
```

---

## Running the Test Suites

### Declarative YAML Smoke Suite (`tiaut run`)

```bash
tiaut run tests/test_lproto_smoke.tiaut.yaml -j 4 --junit tests/artifacts/junit-smoke.xml
```

### Comprehensive `pytest` Unit & Integration Suite

```bash
pytest tests/test_lproto_unit.py -v --junitxml=tests/artifacts/junit-unit.xml
```

### Coverage Matrix

| Area | Blocks Covered | Verified Behaviors |
| :--- | :--- | :--- |
| **Bit & Varint Primitives** | `LProto_ConvertZigZag`, `LProto_ConvertUnZigZag`, `LProto_EncodeVarint`, `LProto_DecodeVarint` | Canonical proto3 vectors (`0`, `150`, `300`, `LInt` min/max, 10-byte `0xFFFF_FFFF_FFFF_FFFF`), overflow rollback (`16#8204`), truncation (`16#8401`), malformed 10th byte (`16#8405`) |
| **Fixed & Length-Delimited** | `LProto_EncodeFixed32/64`, `LProto_DecodeFixed32/64`, `LProto_EncodeString/DecodeString`, `LProto_EncodeBytes/DecodeBytes` | Little-endian IEEE 754 `Real`/`LReal`, empty & 64-byte strings, `> 64`-byte rejection (`16#8404`), zero-copy `bytesOffset`/`bytesLength`, negative length (`16#8205`), source bounds (`16#8206`) |
| **Schema & Unknown Fields** | `LProto_FindFieldIndex`, `LProto_SkipUnknownField`, `LProto_EncodeField`, `LProto_DecodeField` | Wire types `0`/`1`/`2`/`5` skipping, unsupported `3`/`4`/`6`/`7` (`16#8403`), proto3 default omission & explicit empty sub-messages, reserved tags `19000..19999` (`16#8202`/`16#8407`), wire mismatch (`16#8402`), strict unknown rejection (`16#8406`) |
| **Async Message Codecs** | `LProto_EncodeMessage`, `LProto_DecodeMessage` | Single-scan completion (`CC030`), multi-cycle `fieldsPerCycle` chunking, re-triggering on `execute` rising edge, empty message field reset, `PLC-DA014`/`PLC-DA015` error diagnostics (`16#8200`) |
| **Nested Round-Trip** | `ExampleTelemetryCodec` | Full bottom-up sub-message + raw CRC bytes encode and zero-copy top-down decode against golden 30-byte proto3 wire vector |
