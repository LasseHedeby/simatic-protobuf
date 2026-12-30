# Unit Testing `LProto` with `TiaUnitTest`

This directory contains the isolated **TIA Portal / S7-PLCSIM Advanced V8.0+** unit test harness and test suites for [`TiaUnitTest` (`tiaut`)](https://github.com/LasseHedeby/TiaUnitTest).

## Contents

- `harness/` — Disposable TIA Portal SCL/DB test harness (never ship in production projects):
  - `LProtoTestControl.db` — Optimized Global DB exposing shared wire/payload buffers, `LProto_typeField` tables, and structured inputs/outputs for every block.
  - `LProtoTestHarness.scl` — Dispatches all 16 pure `FC`s via `activeBlockId` (`CASE ... ELSE`) and calls `LProto_EncodeMessage`, `LProto_DecodeMessage`, and `ExampleTelemetryCodec` unconditionally (`CC015`).
  - `InstLProtoTestHarness.db` — Single-instance DB for `LProtoTestHarness`.
  - `LProtoTestMain.scl` — Disposable `Main [OB1]` invoking `"InstLProtoTestHarness"()`.
- `build_vsmc.py` — Automated headless builder that uploads all 25 `.udt`/`.scl`/`.db` files in strict topological dependency order to a `TiaUnitTest` Windows Agent (`--enable-openness`) and saves `tests/artifacts/lproto_test.vsmc.zip`.
- `test_lproto_smoke.tiaut.yaml` — Declarative YAML smoke suite (`tiaut run`).
- `test_lproto_unit.py` + `conftest.py` — Full `pytest-tiaut` unit & integration suite covering all 16 pure `FC`s, both PLCopen async `FB`s (`CC030` single-scan + `fieldsPerCycle` multi-scan chunking + `PLC-DA014`/`DA015` diagnostics), and `ExampleTelemetryCodec` against pure-Python proto3 golden wire vectors.

## Quick Start

### 1. Configure Your `TiaUnitTest` Windows Simulation Agent

Ensure your template project on the Windows Agent uses a **standard non-F** CPU (e.g. `Empty_S7_1500`) with **Support simulation during block compilation** enabled (Siemens Openness prohibits downloading fail-safe F-CPU data).

```bash
export TIAUT_AGENT="tia-agent.example.local:50051"
export TIAUT_AUTH_TOKEN="<strong-auth-token>"
export TIAUT_TLS_CA="/path/to/agent-ca.pem"

tiaut doctor
```

### 2. Build (or Export) `tests/artifacts/lproto_test.vsmc.zip`

**Option A — Automated TIA Portal Openness Build (recommended):**

```bash
python3 tests/build_vsmc.py --template Empty_S7_1500
```

**Option B — Manual TIA Portal V21 Import + `tiaut pack-vsmc`:**
1. Import `src/LProto/01_Types/*.udt`, `src/LProto/02_Encoder/*.scl`, `src/LProto/03_Decoder/*.scl`, `examples/ExampleTelemetryCodec.scl`, and `tests/harness/*` (in order: `LProtoTestControl.db` → `LProtoTestHarness.scl` → `InstLProtoTestHarness.db` → `LProtoTestMain.scl`).
2. Enable **Project Properties → Protection → Support simulation during block compilation**, compile, and download to an S7-PLCSIM Advanced V8.0 instance.
3. Power off the virtual PLC and pack its storage folder:
   ```bash
   tiaut pack-vsmc /path/to/plcsim_storage_dir -o tests/artifacts/lproto_test.vsmc.zip
   ```

### 3. Run the Suites

```bash
# Declarative YAML smoke suite (parallel across 4 virtual PLCs)
tiaut run tests/test_lproto_smoke.tiaut.yaml -j 4 --junit tests/artifacts/junit-smoke.xml

# Comprehensive code-first pytest suite (all 19 blocks + all PLC-DA014 error paths)
pytest tests/test_lproto_unit.py -v --junitxml=tests/artifacts/junit-unit.xml
```
