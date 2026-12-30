# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.6] - 2026-12-30

### Added
- **Automated `TiaUnitTest` (`tiaut`) Unit & Integration Test Suite (`tests/`):**
  - Disposable, isolated TIA Portal SCL/DB test harness (`tests/harness/LProtoTestControl.db`, `LProtoTestHarness.scl`, `InstLProtoTestHarness.db`, `LProtoTestMain.scl`) covering all 16 pure `FC`s, `LProto_EncodeMessage`, `LProto_DecodeMessage`, and `ExampleTelemetryCodec` without touching production library blocks (`PLC-RU003`, `CC026`).
  - Topological TIA Portal V20/V21 Openness VSMC build script (`tests/build_vsmc.py`) for S7-PLCSIM Advanced V8.0+.
  - Declarative YAML smoke suite (`tests/test_lproto_smoke.tiaut.yaml`) and 46-case `pytest-tiaut` unit & integration suite (`tests/test_lproto_unit.py`, `tests/conftest.py`) verified against pure-Python proto3 golden wire vectors.
- **Unit Testing Documentation:** Added `docs/guides/unit-testing.md` (included in both the Docusaurus site and the offline PDF manual) and `tests/README.md`.
- **Workspace Maintenance Customizations:** Added `AGENTS.md` and `.agents/skills/lproto-maintainer/SKILL.md`.

### Changed
- Extended `tools/check_scl_style.py` and `.github/workflows/lint.yml` to validate `.db` files and `tests/harness/` alongside `src/` and `examples/`.

## [0.1.5] - 2026-12-29

### Fixed
- **TIA Portal V21 compiler compatibility:** Changed `text` formal parameters on `LProto_EncodeString` (`VAR_INPUT`) and `LProto_DecodeString` (`VAR_OUTPUT`) from `String[64]` to unsized `String` as required by TIA Portal for `FUNCTION` (`FC`) interfaces (while keeping `String[64]` on `LProto_typeField.stringValue`, `VAR_TEMP`, and `FB` interfaces per `PLC-AL004`). Verified full library compilation in TIA Portal V21 with 0 errors.
- **TIA Portal Courier New / external-source ASCII compatibility:** Replaced UTF-8 em-dashes (`—`, `U+2014`) with plain ASCII hyphens (`-`) across all 14 pure `FC` description headers.

### Added
- Permanent CI linter guards in `tools/check_scl_style.py` for `[TIA-ASCII]` (pure 7-bit ASCII in `.scl`/`.udt` files) and `[TIA-FC-STR]` (rejecting `String[n]`/`WString[n]` on `FC` formal parameters).

## [0.1.4] - 2026-12-29

### Changed
- Adopted **SIMATIC PLC Clean Code Guidelines V1.1** (`CC031`–`CC032`):
  - Refactored all 13 pure encoder and decoder `FC`s (`LProto_EncodeVarint`, `LProto_EncodeFixed32`, `LProto_EncodeFixed64`, `LProto_EncodeString`, `LProto_EncodeBytes`, `LProto_EncodeField`, `LProto_DecodeVarint`, `LProto_DecodeFixed32`, `LProto_DecodeFixed64`, `LProto_DecodeBytes`, `LProto_DecodeString`, `LProto_FindFieldIndex`, and `LProto_DecodeField`) to use `CC032` fail-fast `REGION Guard clauses` with early `RETURN;`, deterministic output assignment, and atomic `writeIndex`/`readIndex` rollback on every error path while keeping the happy path flat.
  - Preserved single-exit scan flow (zero early `RETURN;` statements) in stateful FBs (`LProto_EncodeMessage`, `LProto_DecodeMessage`, `ExampleTelemetryCodec`) to guarantee unconditional `R_TRIG` execution (`CC015`) and `REGION Output mapping` (`CC016`).
- Updated all Clean Code standard references across documentation and CI tooling to **V1.1** (`CC001`–`CC032`).

## [0.1.3] - 2026-12-28

### Changed
- Adopted new **CC030** state-machine dispatch rule (alongside updated **CC023** cross-reference):
  - Refactored reusable library FBs `LProto_EncodeMessage` and `LProto_DecodeMessage` to guarded sequential `IF (#statStep = #STEP_*) THEN` transitions with explicit `#tempIsValidStep` invalid-step catch-all (`#STEP_ERR_GENERIC`), cutting latency for small messages (`fieldCount <= fieldsPerCycle`) from 4–5 scans down to **1 PLC scan** while preserving `fieldsPerCycle` chunking for large messages.
  - Preserved strict `CASE ... ELSE` state-machine dispatch in the application-level `ExampleTelemetryCodec` sequence FB (`CC030`).
- Updated all Clean Code standard references across documentation and CI tooling to `CC001`–`CC030`.

## [0.1.2] - 2026-12-27

### Changed
- Adopted updated **CC023** state-machine conventions across `LProto_EncodeMessage`, `LProto_DecodeMessage`, and `ExampleTelemetryCodec`:
  - Changed `#statStep` and all `STEP_*` constants from `DInt` to `UInt` (`0..65535`), using `UINT_TO_DINT(...)` when writing `LProto_typeDiagnostics.stateNumber` (`PLC-DA015`).
  - Added empty ALL-CAPS category divider regions (`REGION ===== CATEGORY =====` / `END_REGION`) and wrapped every individual state-machine step in a dedicated `REGION <Step number> : <Description>` block for TIA Portal Content Window navigation.

## [0.1.1] - 2026-12-26

### Changed
- Added prototype / not-for-production warning banner to `README.md`.
- Linked all **SIMATIC PLC Clean Code Guidelines V1.0** references to `LasseHedeby/siemens-simatic-agentic-skills`.

## [0.1.0] - 2026-12-25

### Added
- Library data types `LProto_typeDiagnostics` and `LProto_typeField` (`PLC-NF004`, `PLC-DA015`).
- Pure proto3 wire-format encoder FCs: `LProto_ConvertZigZag`, `LProto_EncodeVarint`, `LProto_EncodeFixed32`, `LProto_EncodeFixed64`, `LProto_EncodeString`, `LProto_EncodeBytes`, and `LProto_EncodeField`.
- PLCopen single-shot asynchronous encoder FB `LProto_EncodeMessage` with `fieldsPerCycle` scan chunking and `payloadBuffer` support for `bytes` and embedded sub-messages.
- Pure proto3 wire-format decoder FCs: `LProto_ConvertUnZigZag`, `LProto_DecodeVarint`, `LProto_DecodeFixed32`, `LProto_DecodeFixed64`, `LProto_DecodeBytes`, `LProto_DecodeString`, `LProto_SkipUnknownField`, `LProto_FindFieldIndex`, and `LProto_DecodeField`.
- PLCopen single-shot asynchronous decoder FB `LProto_DecodeMessage` with zero-copy `startOffset`/`messageLength` sub-message slicing and configurable `allowUnknownFields`.
- Standalone round-trip example (`examples/telemetry.proto` and `examples/ExampleTelemetryCodec.scl`).
- Automated SIMATIC SCL compliance linter (`tools/check_scl_style.py`) and GitHub Actions CI workflow (`.github/workflows/lint.yml`).
- Single-source documentation pipeline (`docs/`, `website/` Docusaurus v3, `tools/generate_docs.py` with Siemens-style SVG block schematics, `tools/build_release_docs.py`) with GitHub Pages deployment (`.github/workflows/docs.yml`) and release packaging (`.github/workflows/release.yml`) for offline PDF manual and TIA Portal `Shift+F1` `UserDocumentation`.
