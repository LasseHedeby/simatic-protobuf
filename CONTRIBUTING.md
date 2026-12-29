# Contributing to `simatic-protobuf`

Contributions are welcome! All SCL and UDT files in this repository must follow the official **Siemens PLC Programming Style Guide V2.1.0** (`81318674`) and the author's [**SIMATIC PLC Clean Code Guidelines V1.1**](https://github.com/LasseHedeby/siemens-simatic-agentic-skills/blob/main/docs/Clean-Code.md) (`CC001`–`CC032`).

## Mandatory Standards

1. **Language & Naming (`PLC-NF004`–`NF010`, `CC001`–`CC004`):**
   - English (US) exclusively for all identifiers, block headers, and comments.
   - Prefix **every** library object in `src/LProto/` with `LProto_` (blocks `LProto_<UpperCamelCase>`, UDTs `LProto_type<Name>`, NVTs `LProto_nvt<Name>`, unpublished items `LProto_Unpub*`). Standalone example blocks in `examples/` omit the library prefix.
   - Never use `FB_`/`FC_`/`DB_` block-type prefixes or Hungarian data-type prefixes (`bo`, `r32`, `i16`, etc.).
   - Use positive Boolean names only (`CC004`) and `UPPER_SNAKE_CASE` constants (`CC006`).
2. **Purity, Memory & Interfaces (`PLC-PE003`–`PE010`, `CC005`, `CC009`–`CC013`):**
   - Zero `%M` marker memory, zero `Variant` formal parameters, zero direct global DB accesses inside library blocks.
   - Keep `FC`s strictly pure; pass arrays/structs via `VAR_IN_OUT` using `ARRAY[*]`. Validate invalid inputs/preconditions at the top of pure `FC`s with fail-fast guard clauses and early `RETURN;` (assigning all `VAR_OUTPUT` parameters and rolling back `InOut` cursors before returning, `CC032`), and extract complex nested conditionals into pure helper `FC`s (`CC031`). Never use early `RETURN;` in stateful `FB`s where it could bypass unconditional timers/edge detectors (`CC015`) or `REGION Output mapping` (`CC016`).
   - Keep block nesting ≤ 3 levels and use `DInt` for loop/array indices.
3. **Deterministic & Defensive SCL (`PLC-DA008`, `PLC-DA017`, `CC014`–`CC025`):**
   - Call all timers and edge detectors (`R_TRIG`/`F_TRIG`) unconditionally every scan.
   - Initialize all `temp*` variables and write each `VAR_OUTPUT` once in `REGION Output mapping`.
   - Guard all dynamic `ARRAY[*]` accesses with `LOWER_BOUND`/`UPPER_BOUND`, bound all `WHILE`/`REPEAT` loops, include `ELSE` in every `CASE`, and avoid exact `Real`/`LReal` equality.
   - Use `CASE ... ELSE` strictly for all machine/application sequences; reserve sequential `IF (#statStep = #STEP_*) THEN` (with explicit `#tempIsValidStep` invalid-step guard) solely for self-contained reusable library FBs (`CC030`).
4. **Formatting & Versioning (`PLC-ES004`, `PLC-NF003`, `PLC-NF014`, `CC021`–`CC022`, `CC028`–`CC032`):**
   - 2-space indentation, `NF003` `REGION Description header`, named `REGION` blocks, zero dead commented-out code.
   - Use standard Semantic Versioning `x.y.z` (e.g., `0.1.0`, never zero-padded `xxx.yyy.zzz`) in block changelog tables, `CHANGELOG.md`, and Git tags.
   - Parenthesize all relational comparisons `(=, <>, <, <=, >, >=)` (`CC028`).
   - Multi-condition `IF`/`ELSIF`: one condition per line, leading `AND`/`OR`/`XOR` on continuation lines, grouped `(...)` on new lines, and `THEN` on its own line (`CC029`).

## Local Verification

Run the style check before opening a pull request:

```bash
python3 tools/check_scl_style.py src/ examples/
```
