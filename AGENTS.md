---
description: Repository-specific rules for simatic-protobuf (LProto): SemVer, Clean Code attribution, Docusaurus/PDF build pins, and TiaUnitTest release hygiene.
---

# `simatic-protobuf` (`LProto`) Workspace Rules

These repository rules complement the global `simatic-engineering` plugin rules (`Safety V1.6 > Siemens PLC Style Guide V2.1.0 > Guideline V1.6 > Clean-Code.md V1.1 CC001-CC032`).

## 1. Versioning & Documentation Attribution
- **Semantic Versioning (`x.y.z`):** Always use standard `x.y.z` SemVer (e.g., `0.1.5`, never zero-padded `xxx.yyy.zzz`) in every `.scl`/`.udt` changelog table, `CHANGELOG.md`, `website/package.json`, and Git tags (`vX.Y.Z`).
- **Clean Code Attribution:** Always attribute **SIMATIC PLC Clean Code Guidelines V1.1** (`CC001`–`CC032`) to the author's repository (`https://github.com/LasseHedeby/siemens-simatic-agentic-skills/blob/main/docs/Clean-Code.md`), keeping it clearly distinct from the official **Siemens PLC Programming Style Guide V2.1.0** (`81318674`).
- **Prototype Notice:** Keep the `> [!WARNING]` prototype / not-for-production banner in `README.md` until the first production release (`>= v1.0.0`).
- **Neutral Placeholders Only:** Never commit personal hostnames, local LAN IPs, OS usernames, or PoC test tokens into tracked files — use `tia-agent.example.local:50051`, RFC-5737 `192.0.2.x`, and `<strong-auth-token>`.

## 2. Fragile Documentation Build Pins
- **Docusaurus v3 (`website/package.json`):** Do **not** remove or bump the `"overrides"` pins (`"mermaid": "11.17.2"`, `"webpack": "5.105.4"`) or `@mermaid-js/layout-elk` without verifying a full `npm run build` and live Mermaid diagram rendering (`mermaid` 13 breaks `@docusaurus/theme-mermaid` `initialize`, and `webpack` 5.106+ breaks Docusaurus 3.10.x).
- **Offline PDF Manual (`tools/build_release_docs.py`):** Never pass `-w` to `@mermaid-js/mermaid-cli` (`mmdc` v11+ rejects `-w`).
- **Single-Source API Reference:** Never hand-edit `docs/reference/*.md` or `docs/reference/assets/schematics/*.svg`; edit `.scl`/`.udt` sources or `tools/generate_docs.py` and regenerate with `python3 tools/generate_docs.py`.

## 3. Library Purity & `TiaUnitTest` Isolation
- Keep all production library files under `src/LProto/` strictly prefixed with `LProto_` (`LProto_type*` for UDTs), pure 7-bit ASCII (`TIA-ASCII`), unsized `String` on `FC` formal parameters (`TIA-FC-STR`), and zero global DB or test-hook references (`PLC-RU003`, `PLC-RU004`, `CC026`).
- Keep all test scaffolding strictly isolated in `tests/harness/` and keep `tests/artifacts/` gitignored.
