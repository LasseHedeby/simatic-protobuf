# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
