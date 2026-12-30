---
name: lproto-maintainer
description: >-
  Maintains, audits, unit-tests (TiaUnitTest), regenerates documentation for, and
  releases simatic-protobuf (LProto). Use when updating LProto SCL/UDT blocks,
  syncing Clean Code rules, running TiaUnitTest suites against PLCSIM Advanced,
  or cutting a new v0.x.y GitHub Release.
---

# `LProto` Maintainer Runbook

## 1. Local Verification Pipeline (Mandatory Before Every Commit)

Run all static, style, and documentation-sync checks from the repository root:

```bash
python3 -m py_compile tools/check_scl_style.py tools/generate_docs.py tools/build_release_docs.py tests/build_vsmc.py tests/conftest.py tests/test_lproto_unit.py
python3 tools/generate_docs.py && python3 tools/generate_docs.py --check
python3 tools/check_scl_style.py src/ examples/ tests/harness/
python3 ~/.gemini/config/plugins/simatic-engineering/skills/simatic-code-audit/scripts/audit_simatic.py src/ examples/ tests/harness/ --stage SAT
```

Expected: `0` style violations, `PASS` (`0` findings) on `SAT` audit, and all generated docs in sync.

## 2. `TiaUnitTest` Build & Execution (S7-PLCSIM Advanced V8.0+)

1. Ensure the Windows `TiaUnitTest` Agent is running with `--enable-openness --template-dir <dir>` and a **standard non-F** template CPU (e.g. `Empty_S7_1500`) with **Support simulation during block compilation** enabled (Siemens Openness prohibits downloading fail-safe F-CPU data).
2. Configure environment variables (never hardcode personal hostnames or tokens in tracked files):
   ```bash
   export TIAUT_AGENT="tia-agent.example.local:50051"
   export TIAUT_AUTH_TOKEN="<strong-auth-token>"
   export TIAUT_TLS_CA="/path/to/agent-ca.pem"
   ```
3. Build the cached VSMC snapshot in exact topological dependency order (`0..70`):
   ```bash
   python3 tests/build_vsmc.py --template Empty_S7_1500
   ```
4. Execute both suites:
   ```bash
   tiaut run tests/test_lproto_smoke.tiaut.yaml -j 4 --junit tests/artifacts/junit-smoke.xml
   pytest tests/test_lproto_unit.py -v --junitxml=tests/artifacts/junit-unit.xml
   ```
   *(When adding new `pytest-tiaut` tests for `LWord`/`ULInt` values `>= 2^63`, always wrap them in `IecValue(val, "LWORD")` / `IecValue(val, "ULINT")` so Protobuf encodes `uint_val`.)*

## 3. Release Procedure (`vX.Y.Z`)

1. Bump version (`x.y.z` SemVer) in:
   - Modified `.scl`/`.udt` changelog tables
   - `CHANGELOG.md`
   - `website/package.json`
2. Run Section 1 verification and check for accidental personal/PoC strings (personal hostnames, LAN IPs, local usernames, test tokens).
3. Fetch remote first in case `README.md` was edited directly on GitHub:
   ```bash
   git fetch origin
   ```
4. Commit, push `main`, create annotated tag `vX.Y.Z`, and push the tag:
   ```bash
   git push origin main
   git tag -a vX.Y.Z -m "Release vX.Y.Z: <summary>"
   git push origin vX.Y.Z
   ```
   *(If pushing changes under `.github/workflows/`, `gh` requires the `workflow` OAuth scope: `gh auth refresh -s workflow`.)*
5. Watch `.github/workflows/release.yml` via `gh run watch --exit-status`, verify `gh release view vX.Y.Z` publishes all three assets (`LProto_vX.Y.Z_Manual.pdf`, `LProto_vX.Y.Z_Sources.zip`, `LProto_vX.Y.Z_TIA_UserDoc.zip`), and confirm `docs.yml` & `lint.yml` are green.
