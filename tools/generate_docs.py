#!/usr/bin/env python3
"""
Auto-generates SIMATIC LProto API reference Markdown from TIA Portal .scl / .udt sources.

Usage:
  python3 tools/generate_docs.py          # Generate/update docs/reference/**/*.md
  python3 tools/generate_docs.py --check  # Fail (exit 1) if docs are out of sync with src/
"""

from __future__ import annotations

import argparse
import dataclasses
import pathlib
import re
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src" / "LProto"
DOCS_REF_ROOT = REPO_ROOT / "docs" / "reference"

# Human-readable parameter descriptions used when an SCL parameter has no inline comment.
PARAM_DESCRIPTIONS: dict[str, str] = {
    "execute": "Rising edge starts a new single-shot encode or decode operation (PLCopen `PLC-DA012`).",
    "done": "`TRUE` for at least one scan when execution completes without error; held while `execute` remains `TRUE`.",
    "busy": "`TRUE` while multi-cycle execution is in progress.",
    "error": "`TRUE` when execution terminates with an error (inspect `status` and `diagnostics`).",
    "status": "Standardized `PLC-DA014` hex status/error code (`16#0000` OK, `16#70xx` active/idle, `16#8xxx` error).",
    "diagnostics": "Extended diagnostics (`status`, `subfunctionStatus`, `stateNumber`) per `PLC-DA015`.",
    "fieldCount": "Number of active `LProto_typeField` entries to process starting at `LOWER_BOUND(fields, 1)`.",
    "includeDefaults": "When `TRUE`, emits proto3 default scalar values (`0`, `0.0`, `FALSE`, `''`); when `FALSE`, omits defaults per proto3 spec.",
    "fieldsPerCycle": "Maximum number of fields processed per OB1 scan to bound deterministic cycle time (minimum `1`).",
    "encodedLength": "Total number of Protobuf wire bytes written to `buffer` when `done` is `TRUE`.",
    "fields": "Caller-owned `ARRAY[*]` of `LProto_typeField` descriptors (passed by reference via `InOut`).",
    "payloadBuffer": "Source byte array holding raw `bytes` slices or pre-encoded embedded sub-messages referenced by `bytesOffset`/`bytesLength`.",
    "buffer": "Destination TX wire buffer (encoder) or source RX wire buffer (decoder), passed via `InOut`.",
    "startOffset": "Starting byte index in `buffer` where the message (or embedded sub-message slice) begins.",
    "messageLength": "Exact byte length of the Protobuf message (or embedded sub-message) to decode.",
    "allowUnknownFields": "When `TRUE`, skips unrecognized wire fields per proto3 forward compatibility; when `FALSE`, aborts with `16#8406`.",
    "decodedFieldCount": "Number of matched schema fields decoded from the wire stream.",
    "unknownFieldCount": "Number of unrecognized wire fields safely skipped during decoding.",
    "value": "Signed 64-bit integer value (`LInt`) to convert using Protobuf ZigZag mapping.",
    "rawBits": "Raw unsigned bit pattern (`DWord` / `LWord`) representing varint, ZigZag, or IEEE 754 wire bits.",
    "writeIndex": "Current byte cursor inside `buffer`; advanced by bytes written or rolled back on error.",
    "readIndex": "Current byte cursor inside `buffer`; advanced by bytes consumed or rolled back on error.",
    "endIndex": "Inclusive last valid byte index of the current message slice inside `buffer`.",
    "text": "Bounded 7-bit ASCII/UTF-8 string (`String[64]`) per `PLC-AL004`.",
    "sourceOffset": "Start index inside `sourceBuffer` for the `bytes` or embedded message payload.",
    "byteLength": "Number of raw payload bytes to copy from `sourceBuffer`.",
    "sourceBuffer": "Source byte array containing the `bytes` or pre-encoded sub-message payload.",
    "field": "Single `LProto_typeField` descriptor to validate and serialize.",
    "bytesOffset": "Zero-copy start index inside `buffer` where the decoded `bytes` or embedded sub-message begins.",
    "bytesLength": "Decoded byte length of the `bytes` or embedded sub-message payload.",
    "wireType": "3-bit Protobuf wire type (`0`=Varint, `1`=I64, `2`=LEN, `5`=I32).",
    "fieldNumber": "Protobuf tag field number (`1..536870911`, excluding reserved `19000..19999`).",
    "isFound": "`TRUE` if a matching `fieldNumber` entry exists in `fields`.",
    "wasDecoded": "`TRUE` if the wire field matched a schema entry and was decoded into `fields`.",
    "wasUnknown": "`TRUE` if the wire field was unrecognized and skipped (`allowUnknownFields = TRUE`).",
}

STATUS_DESCRIPTIONS: dict[str, str] = {
    "STATUS_OK": "Operation succeeded with no errors.",
    "STATUS_EXECUTION_OK": "Command finished successfully with no warnings.",
    "STATUS_NO_CALL": "Idle — no command active.",
    "STATUS_FIRST_CALL": "First cyclic call after rising edge on `execute`.",
    "STATUS_SUBSEQUENT_CALL": "Follow-up cyclic call while execution is active.",
    "ERR_INVALID_PARAMETER": "Invalid input parameter (`fieldCount`, `fieldsPerCycle`, `startOffset`, or `messageLength`).",
    "ERR_INVALID_FIELD_NUM": "Invalid Protobuf field number (`< 1`, `> 536870911`, or reserved `19000..19999`).",
    "ERR_INVALID_FIELD_TYPE": "Unsupported `fieldType` code in `LProto_typeField`.",
    "ERR_BUFFER_OVERFLOW": "Insufficient space remaining in destination TX `buffer`.",
    "ERR_INVALID_BYTES_LEN": "Negative `bytesLength` supplied on `FIELD_BYTES` / `FIELD_MESSAGE`.",
    "ERR_SOURCE_BOUNDS": "`bytesOffset` + `bytesLength` falls outside `payloadBuffer` / `sourceBuffer` bounds.",
    "ERR_TRUNCATED_MESSAGE": "Unexpected end of RX buffer before field or length-delimited payload completed.",
    "ERR_WIRE_TYPE_MISMATCH": "Wire type on incoming stream does not match schema `fieldType`.",
    "ERR_UNSUPPORTED_WIRE": "Unsupported wire type (deprecated proto2 groups `3`/`4` or invalid `6`/`7`).",
    "ERR_STRING_TOO_LONG": "Decoded string byte length exceeds `String[64]` capacity.",
    "ERR_MALFORMED_VARINT": "Varint exceeds 64 bits (10th byte continuation bit set or value `> 1`).",
    "ERR_UNKNOWN_FIELD": "Unrecognized field tag received while `allowUnknownFields = FALSE`.",
    "ERR_INVALID_TAG": "Decoded wire tag contains an invalid or reserved field number.",
    "ERR_UNDEFINED_STATE": "Internal state machine entered an undefined step.",
    "ERR_VARINT_LIMIT": "Varint encoder loop guard (`MAX_VARINT_BYTES`) exceeded.",
}


@dataclasses.dataclass
class ParamInfo:
    name: str
    direction: str
    dtype: str
    default: str
    comment: str


@dataclasses.dataclass
class ConstInfo:
    name: str
    dtype: str
    value: str
    comment: str


@dataclasses.dataclass
class BlockDoc:
    kind: str  # "TYPE" | "FUNCTION" | "FUNCTION_BLOCK"
    name: str
    return_type: str
    version: str
    rel_source: str
    category: str  # "types" | "encoder" | "decoder"
    header: dict[str, str]
    changelog: list[tuple[str, str, str, str]]
    params: list[ParamInfo]
    status_consts: list[ConstInfo]
    step_consts: list[ConstInfo]
    raw_source: str


def split_comment(line: str) -> tuple[str, str]:
    in_str = False
    for i, ch in enumerate(line):
        if ch == "'":
            in_str = not in_str
        elif not in_str and ch == "/" and i + 1 < len(line) and line[i + 1] == "/":
            return line[:i].strip(), line[i + 2:].strip()
    return line.strip(), ""


def parse_udt(path: pathlib.Path) -> BlockDoc:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    name = path.stem
    version = "0.1"
    params: list[ParamInfo] = []
    in_struct = False

    for raw in lines:
        code, comment = split_comment(raw)
        m_type = re.match(r'^TYPE\s+"?([A-Za-z0-9_]+)"?', code, re.I)
        if m_type:
            name = m_type.group(1)
            continue
        m_ver = re.match(r"^VERSION\s*:\s*(\S+)", code, re.I)
        if m_ver:
            version = m_ver.group(1)
            continue
        if re.match(r"^STRUCT\b", code, re.I):
            in_struct = True
            continue
        if re.match(r"^END_STRUCT\b", code, re.I):
            in_struct = False
            continue
        if in_struct and ":" in code:
            m = re.match(r"^([A-Za-z0-9_]+)\s*:\s*([^;:=]+?)(?:\s*:=\s*([^;]+))?\s*;", code)
            if m:
                params.append(ParamInfo(
                    name=m.group(1),
                    direction="Member",
                    dtype=m.group(2).strip().replace('"', ""),
                    default=(m.group(3) or "—").strip(),
                    comment=comment or "—",
                ))

    return BlockDoc(
        kind="TYPE",
        name=name,
        return_type="",
        version=version,
        rel_source=path.relative_to(REPO_ROOT).as_posix(),
        category="types",
        header={"Comment/Function": "PLC Data Type (UDT) for the LProto library."},
        changelog=[],
        params=params,
        status_consts=[],
        step_consts=[],
        raw_source=text.strip(),
    )


def parse_scl(path: pathlib.Path, category: str) -> BlockDoc:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    kind = "FUNCTION"
    name = path.stem
    return_type = ""
    version = "0.1"
    header: dict[str, str] = {}
    changelog: list[tuple[str, str, str, str]] = []
    params: list[ParamInfo] = []
    status_consts: list[ConstInfo] = []
    step_consts: list[ConstInfo] = []

    in_var: str | None = None
    in_body = False
    in_header = False

    dir_map = {
        "VAR_INPUT": "Input",
        "VAR_OUTPUT": "Output",
        "VAR_IN_OUT": "InOut",
    }

    for raw in lines:
        code, comment = split_comment(raw)

        m_blk = re.match(
            r'^(FUNCTION_BLOCK|FUNCTION)\s+"?([A-Za-z0-9_]+)"?(?:\s*:\s*([A-Za-z0-9_"]+))?',
            code, re.I
        )
        if m_blk and not in_body:
            kind = m_blk.group(1).upper()
            name = m_blk.group(2)
            return_type = (m_blk.group(3) or "").replace('"', "").strip()
            continue

        m_ver = re.match(r"^VERSION\s*:\s*(\S+)", code, re.I)
        if m_ver and not in_body:
            version = m_ver.group(1)
            continue

        m_var = re.match(r"^(VAR_INPUT|VAR_OUTPUT|VAR_IN_OUT|VAR_TEMP|VAR\s+CONSTANT|VAR)\b", code, re.I)
        if m_var and not in_body:
            in_var = re.sub(r"\s+", " ", m_var.group(1).upper())
            continue
        if re.match(r"^END_VAR\b", code, re.I) and not in_body:
            in_var = None
            continue
        if re.match(r"^BEGIN\b", code, re.I):
            in_body = True
            in_var = None
            continue

        if in_var and ":" in code:
            m = re.match(
                r"^([A-Za-z0-9_]+)\s*(?:\{[^}]*\})?\s*:\s*([^;:=]+?)(?:\s*:=\s*([^;]+))?\s*;",
                code
            )
            if m:
                vname = m.group(1)
                vtype = m.group(2).strip().replace('"', "")
                vdef = (m.group(3) or "—").strip()
                if in_var in dir_map:
                    desc = comment or PARAM_DESCRIPTIONS.get(vname, "—")
                    params.append(ParamInfo(vname, dir_map[in_var], vtype, vdef, desc))
                elif in_var == "VAR CONSTANT":
                    if vname.startswith(("STATUS_", "ERR_")):
                        cdesc = comment or STATUS_DESCRIPTIONS.get(vname, "—")
                        status_consts.append(ConstInfo(vname, vtype, vdef, cdesc))
                    elif vname.startswith("STEP_"):
                        step_consts.append(ConstInfo(vname, vtype, vdef, comment or "—"))
            continue

        if in_body:
            if re.match(r"^REGION\s+Description\s+header\b", code, re.I):
                in_header = True
                continue
            if in_header and re.match(r"^END_REGION\b", code, re.I):
                in_header = False
                continue
            if in_header and comment:
                m_kv = re.match(
                    r"^(Title|Comment/Function|Library/Family|Author|Tested on System|Engineering|Restrictions|Requirements):\s*(.+)$",
                    comment
                )
                if m_kv:
                    header[m_kv.group(1)] = m_kv.group(2).strip()
                    continue
                m_cl = re.match(r"^(\d{3}\.\d{3}\.\d{3})\s*\|\s*(\d{4}-\d{2}-\d{2})\s*\|\s*([^|]+)\|\s*(.+)$", comment)
                if m_cl:
                    changelog.append((
                        m_cl.group(1).strip(),
                        m_cl.group(2).strip(),
                        m_cl.group(3).strip(),
                        m_cl.group(4).strip(),
                    ))

    return BlockDoc(
        kind=kind,
        name=name,
        return_type=return_type,
        version=version,
        rel_source=path.relative_to(REPO_ROOT).as_posix(),
        category=category,
        header=header,
        changelog=changelog,
        params=params,
        status_consts=status_consts,
        step_consts=step_consts,
        raw_source=text.strip(),
    )


def render_block_md(doc: BlockDoc) -> str:
    lines: list[str] = [
        "<!-- AUTO-GENERATED by tools/generate_docs.py — do not edit manually. -->",
        "",
        f"# `{doc.name}`",
        "",
    ]

    summary = doc.header.get("Comment/Function", "")
    if summary:
        lines += [f"> {summary}", ""]

    # Overview metadata table
    lines += [
        "## Overview",
        "",
        "| Property | Value |",
        "| :--- | :--- |",
        f"| **Block Type** | `{doc.kind}` |",
    ]
    if doc.return_type:
        lines.append(f"| **Return Value** | `{doc.return_type}` |")
    lines.append(f"| **Source File** | `{doc.rel_source}` |")
    lines.append(f"| **TIA Version Tag** | `{doc.version}` |")
    for key in ("Library/Family", "Tested on System", "Restrictions", "Requirements"):
        if key in doc.header:
            lines.append(f"| **{key}** | {doc.header[key]} |")
    lines.append("")

    # Interface / UDT Members table
    if doc.kind == "TYPE":
        lines += [
            "## Structure Members",
            "",
            "| Member | Data Type | Default | Description |",
            "| :--- | :--- | :--- | :--- |",
        ]
        for p in doc.params:
            lines.append(f"| `{p.name}` | `{p.dtype}` | `{p.default}` | {p.comment} |")
        lines += [
            "",
            "## Declaration",
            "",
            "```scl",
            doc.raw_source,
            "```",
            "",
        ]
    else:
        lines += [
            "## Interface Parameters",
            "",
            "| Parameter | Direction | Data Type | Default | Description |",
            "| :--- | :---: | :--- | :--- | :--- |",
        ]
        for p in doc.params:
            default_cell = f"`{p.default}`" if p.default != "—" else "—"
            lines.append(f"| `{p.name}` | **{p.direction}** | `{p.dtype}` | {default_cell} | {p.comment} |")
        if doc.return_type:
            ret_desc = (
                "Standardized `PLC-DA014` status/error code (`16#0000` on success)."
                if doc.return_type == "Word"
                else "Computed function return value."
            )
            lines.append(f"| `Return` | **Return** | `{doc.return_type}` | — | {ret_desc} |")
        lines.append("")

    # Status / Error Codes
    if doc.status_consts:
        lines += [
            "## Status & Error Codes",
            "",
            "| Constant | Value | Meaning |",
            "| :--- | :---: | :--- |",
        ]
        for c in doc.status_consts:
            lines.append(f"| `{c.name}` | `{c.value}` | {c.comment} |")
        lines.append("")

    # State Machine Steps (for FBs)
    if doc.step_consts:
        lines += [
            "## Internal State Machine Steps (`CC023`)",
            "",
            "Exposed via `diagnostics.stateNumber` when an error occurs (do not inspect internal `#statStep` externally per `PLC-DA006` / `CC024`).",
            "",
            "| Step Constant | Step Number |",
            "| :--- | ---: |",
        ]
        for c in doc.step_consts:
            lines.append(f"| `{c.name}` | `{c.value}` |")
        lines.append("")

    # Change log
    if doc.changelog:
        lines += [
            "## Change Log",
            "",
            "| Version | Date | Author | Changes |",
            "| :--- | :--- | :--- | :--- |",
        ]
        for ver, dt, author, msg in doc.changelog:
            lines.append(f"| `{ver}` | {dt} | {author} | {msg} |")
        lines.append("")

    return "\n".join(lines)


def render_reference_index(docs: list[BlockDoc]) -> str:
    lines = [
        "<!-- AUTO-GENERATED by tools/generate_docs.py — do not edit manually. -->",
        "",
        "# API Reference",
        "",
        "Every library type, encoder block, and decoder block in `src/LProto/` is documented below directly from its TIA Portal source file.",
        "",
    ]

    sections = [
        ("types", "PLC Data Types (`01_Types`)"),
        ("encoder", "Encoder Blocks (`02_Encoder`)"),
        ("decoder", "Decoder Blocks (`03_Decoder`)"),
    ]
    for cat, title in sections:
        group = [d for d in docs if d.category == cat]
        lines += [
            f"## {title}",
            "",
            "| Name | Kind | Summary |",
            "| :--- | :---: | :--- |",
        ]
        for d in group:
            summary = d.header.get("Comment/Function", "—")
            lines.append(f"| [`{d.name}`]({cat}/{d.name}.md) | `{d.kind}` | {summary} |")
        lines.append("")

    lines += [
        "## Cross-Cutting References",
        "",
        "- [Status & Error Codes (`PLC-DA014`)](status-codes.md)",
        "",
    ]
    return "\n".join(lines)


def collect_blocks() -> list[BlockDoc]:
    docs: list[BlockDoc] = []
    for p in sorted((SRC_ROOT / "01_Types").glob("*.udt")):
        docs.append(parse_udt(p))
    for p in sorted((SRC_ROOT / "02_Encoder").glob("*.scl")):
        docs.append(parse_scl(p, "encoder"))
    for p in sorted((SRC_ROOT / "03_Decoder").glob("*.scl")):
        docs.append(parse_scl(p, "decoder"))
    return docs


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate or verify LProto API reference Markdown.")
    parser.add_argument("--check", action="store_true", help="Fail if generated docs differ from disk.")
    args = parser.parse_args()

    docs = collect_blocks()
    expected: dict[pathlib.Path, str] = {
        DOCS_REF_ROOT / "index.md": render_reference_index(docs),
    }
    for doc in docs:
        expected[DOCS_REF_ROOT / doc.category / f"{doc.name}.md"] = render_block_md(doc)

    if args.check:
        out_of_sync: list[str] = []
        for target, content in sorted(expected.items()):
            if not target.exists():
                out_of_sync.append(f"MISSING: {target.relative_to(REPO_ROOT)}")
            elif target.read_text(encoding="utf-8") != content:
                out_of_sync.append(f"STALE:   {target.relative_to(REPO_ROOT)}")
        if out_of_sync:
            print("Documentation is out of sync with src/LProto/:", file=sys.stderr)
            for item in out_of_sync:
                print(f"  {item}", file=sys.stderr)
            print("\nRun: python3 tools/generate_docs.py", file=sys.stderr)
            return 1
        print(f"PASS: All {len(expected)} generated reference docs match src/LProto/.")
        return 0

    for target, content in sorted(expected.items()):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    print(f"Generated {len(expected)} API reference Markdown files under docs/reference/.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
