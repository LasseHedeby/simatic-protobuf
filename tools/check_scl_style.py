#!/usr/bin/env python3
"""
Lightweight CI compliance checker for SIMATIC S7-1500 SCL & UDT sources.

Verifies key official Siemens Programming Style Guide V2.1.0 (PLC-*) and
SIMATIC PLC Clean Code Guidelines V1.1 (CC001-CC032,
https://github.com/LasseHedeby/siemens-simatic-agentic-skills/blob/main/docs/Clean-Code.md) rules:
  - PLC-NF004: LProto_ prefix on all library blocks & UDTs in src/LProto/
  - PLC-PE004: No Variant formal parameters
  - PLC-DA017: Mandatory ELSE branch in every CASE
  - CC002/CC004/CC005: No FB_/FC_/DB_ prefixes, no negative Booleans, no %M memory
  - CC014/CC015/CC017: Direct Booleans, unconditional timers/triggers, guarded WHILE/REPEAT
  - CC021/CC022/CC024: REGION structure, no commented-out code, no external .stat* reads
  - CC028/CC029: Parenthesized comparisons & leading-operator multi-line IF/ELSIF
"""

from __future__ import annotations

import pathlib
import re
import sys

SUPPORTED_EXTS = {".scl", ".udt", ".db"}
LEGACY_PREFIX_RE = re.compile(r"^(FB|FC|DB)(_|[A-Z])")
HUNGARIAN_RE = re.compile(r"^(bo|r32|r64|i16|i32|u16|u32|ibo|qbo|dw|str)[A-Z]")
NEG_BOOL_RE = re.compile(r"^(isNot|not[A-Z]|no(Error|Fault|Alarm|Ready)|disable[A-Z]|prevent[A-Z])")
MARKER_RE = re.compile(r"(?<![A-Za-z0-9_])%M[BWDL]?\d+(?:\.\d+)?\b", re.I)
BOOL_CMP_RE = re.compile(r"(?<!:)(?:=|<>)\s*(?:TRUE|FALSE)\b", re.I)
EXT_STAT_RE = re.compile(r"\.stat[A-Z][A-Za-z0-9_]*\b")
DEAD_CODE_RE = re.compile(r"^\s*//.*\b(END_IF|END_CASE|END_FOR|END_WHILE)\s*;|^\s*//\s*#[A-Za-z0-9_]+\s*:=")
TIMER_RE = re.compile(r"\b(TON_TIME|TOF_TIME|TP_TIME|TON|TOF|TP|R_TRIG|F_TRIG)\b", re.I)
LOGIC_OP_RE = re.compile(r"\b(AND|OR|XOR)\b", re.I)
TRAILING_LOGIC_RE = re.compile(r"\b(AND|OR|XOR)\s*$", re.I)


def strip_comment(line: str) -> tuple[str, str]:
    in_str = False
    for idx, ch in enumerate(line):
        if ch == "'":
            in_str = not in_str
        elif not in_str and ch == "/" and idx + 1 < len(line) and line[idx + 1] == "/":
            return line[:idx], line[idx:]
    return line, ""


def has_unparenthesized_cmp(expr: str) -> bool:
    depth = 0
    i = 0
    while i < len(expr):
        ch = expr[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif depth == 0:
            two = expr[i:i + 2]
            if two in {":=", "=>"}:
                i += 2
                continue
            if two in {"<>", "<=", ">="} or ch in {"=", "<", ">"}:
                return True
        i += 1
    return False


def check_file(path: pathlib.Path) -> list[str]:
    errors: list[str] = []
    lines = path.read_text(encoding="utf-8").splitlines()
    is_library_file = "src/LProto" in path.as_posix()

    in_var: str | None = None
    in_body = False
    in_header = False
    block_type: str | None = None
    block_name = ""
    has_region = False
    timers: set[str] = set()
    case_stack: list[tuple[int, bool]] = []
    cond_depth = 0
    in_if_cond = False
    if_cond_lines = 0
    loop_start: int | None = None
    loop_buf: list[str] = []

    for lineno, raw in enumerate(lines, start=1):
        if any(ord(ch) > 127 for ch in raw):
            errors.append(f"{path}:{lineno}: [TIA-ASCII] Non-ASCII character detected (breaks TIA Portal Courier New/source import)")
        code, comment = strip_comment(raw)
        s = code.strip()
        u = s.upper()

        if re.match(r"^REGION\s+Description\s+header\b", s, re.I):
            in_header = True
        elif in_header and re.match(r"^END_REGION\b", s, re.I):
            in_header = False

        if comment and not in_header and DEAD_CODE_RE.search(comment):
            errors.append(f"{path}:{lineno}: [CC022] Commented-out dead code detected")

        m_type = re.match(r'^TYPE\s+"?([A-Za-z0-9_]+)"?', s, re.I)
        if m_type:
            tname = m_type.group(1)
            if is_library_file and not tname.startswith("LProto_type"):
                errors.append(f"{path}:{lineno}: [PLC-NF004] Library UDT '{tname}' must use LProto_type* prefix")
            continue

        m_blk = re.match(r'^(FUNCTION_BLOCK|FUNCTION|DATA_BLOCK)\s+"?([A-Za-z0-9_]+)"?', s, re.I)
        if m_blk:
            block_type, block_name = m_blk.group(1).upper(), m_blk.group(2)
            has_region = False
            in_body = False
            in_var = None
            timers.clear()
            cond_depth = 0
            if LEGACY_PREFIX_RE.match(block_name):
                errors.append(f"{path}:{lineno}: [CC002] Legacy block prefix on '{block_name}'")
            if is_library_file and not block_name.startswith("LProto_"):
                errors.append(f"{path}:{lineno}: [PLC-NF004] Library block '{block_name}' must use LProto_ prefix")
            continue

        if re.match(r"^END_(FUNCTION_BLOCK|FUNCTION|DATA_BLOCK)\b", s, re.I):
            if block_type in {"FUNCTION_BLOCK", "FUNCTION"} and in_body and not has_region:
                errors.append(f"{path}:{lineno}: [CC021] Block '{block_name}' has no REGION blocks")
            block_type = None
            in_body = False
            in_var = None
            cond_depth = 0
            continue

        m_var = re.match(r"^(VAR_INPUT|VAR_OUTPUT|VAR_IN_OUT|VAR_TEMP|VAR\s+CONSTANT|VAR)\b", s, re.I)
        if m_var and not in_body:
            in_var = re.sub(r"\s+", " ", m_var.group(1).upper())
            continue
        if re.match(r"^END_VAR\b", s, re.I) and not in_body:
            in_var = None
            continue
        if re.match(r"^BEGIN\b", s, re.I):
            in_body = True
            in_var = None
            continue

        if in_var and ":" in s:
            m_decl = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*(?:\{[^}]*\})?\s*:\s*([^;:=]+)", s)
            if m_decl:
                vname, vtype = m_decl.group(1), m_decl.group(2).strip()
                if in_var != "VAR CONSTANT":
                    if HUNGARIAN_RE.match(vname):
                        errors.append(f"{path}:{lineno}: [PLC-NF007] Hungarian prefix on '{vname}'")
                    if vtype.upper() == "BOOL" and NEG_BOOL_RE.match(vname):
                        errors.append(f"{path}:{lineno}: [CC004] Negative Boolean '{vname}'")
                if in_var in {"VAR_INPUT", "VAR_OUTPUT", "VAR_IN_OUT"} and re.match(r"^Variant\b", vtype, re.I):
                    errors.append(f"{path}:{lineno}: [PLC-PE004] Variant formal parameter '{vname}'")
                if (
                    block_type == "FUNCTION"
                    and in_var in {"VAR_INPUT", "VAR_OUTPUT", "VAR_IN_OUT"}
                    and re.match(r"^W?String\s*\[", vtype, re.I)
                ):
                    errors.append(
                        f"{path}:{lineno}: [TIA-FC-STR] FC formal parameter '{vname}' must use unsized String (TIA Portal rejects String[n] on FC interfaces)"
                    )
                if in_var == "VAR" and TIMER_RE.search(vtype):
                    timers.add(vname)
            continue

        if not in_body or not s:
            continue

        if re.match(r"^REGION\b", s, re.I):
            has_region = True
        if MARKER_RE.search(s):
            errors.append(f"{path}:{lineno}: [CC005] Legacy marker memory %M used")
        if BOOL_CMP_RE.search(s):
            errors.append(f"{path}:{lineno}: [CC014] Explicit comparison to TRUE/FALSE")
        if EXT_STAT_RE.search(s):
            errors.append(f"{path}:{lineno}: [CC024] External .stat* access")

        if re.match(r"^IF\b", u):
            cond_depth += 1
            in_if_cond = True
            if_cond_lines = 0
        elif re.match(r"^ELSIF\b", u):
            in_if_cond = True
            if_cond_lines = 0
        elif re.match(r"^END_IF\b", u):
            cond_depth = max(0, cond_depth - 1)
            in_if_cond = False

        if in_if_cond:
            if_cond_lines += 1
            ends_then = bool(re.search(r"\bTHEN\s*$", u))
            expr = re.sub(r"^(?:IF|ELSIF)\b", "", s, flags=re.I).strip()
            expr = re.sub(r"\bTHEN\s*$", "", expr, flags=re.I).strip()
            if expr:
                if TRAILING_LOGIC_RE.search(expr):
                    errors.append(f"{path}:{lineno}: [CC029] Trailing logical operator in IF/ELSIF")
                body = re.sub(r"^(?:AND|OR|XOR)\b", "", expr, flags=re.I).strip()
                if LOGIC_OP_RE.search(body) and not TRAILING_LOGIC_RE.search(expr):
                    errors.append(f"{path}:{lineno}: [CC029] Multiple conditions on one IF/ELSIF line")
                if has_unparenthesized_cmp(body):
                    errors.append(f"{path}:{lineno}: [CC028] Unparenthesized comparison in IF/ELSIF")
                if ends_then and if_cond_lines > 1:
                    errors.append(f"{path}:{lineno}: [CC029] Multi-line IF/ELSIF must place THEN on its own line")
            if ends_then:
                in_if_cond = False

        if re.match(r"^CASE\b", u):
            cond_depth += 1
            case_stack.append((lineno, False))
        elif re.match(r"^ELSE\b", u) and case_stack:
            case_stack[-1] = (case_stack[-1][0], True)
        elif re.match(r"^END_CASE\b", u):
            cond_depth = max(0, cond_depth - 1)
            if case_stack:
                start_ln, has_else = case_stack.pop()
                if not has_else:
                    errors.append(f"{path}:{start_ln}: [PLC-DA017] CASE missing mandatory ELSE branch")

        if cond_depth > 0:
            for tname in timers:
                if re.search(rf"#?{re.escape(tname)}\s*\(", s):
                    errors.append(f"{path}:{lineno}: [CC015] Timer/trigger '{tname}' called conditionally")

        if re.match(r"^(WHILE|REPEAT)\b", u):
            loop_start = lineno
            loop_buf = [u]
        elif loop_start is not None:
            loop_buf.append(u)
            if re.match(r"^END_(WHILE|REPEAT)\b", u):
                if not re.search(r"MAX_|ITER|LIMIT|GUARD", " ".join(loop_buf)):
                    errors.append(f"{path}:{loop_start}: [CC017] Unbounded WHILE/REPEAT loop")
                loop_start = None
                loop_buf = []

    return errors


def main(argv: list[str]) -> int:
    targets = argv[1:] or ["src", "examples"]
    files: list[pathlib.Path] = []
    for raw in targets:
        p = pathlib.Path(raw)
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS:
            files.append(p)
        elif p.is_dir():
            files.extend(sorted(c for c in p.rglob("*") if c.is_file() and c.suffix.lower() in SUPPORTED_EXTS))

    if not files:
        print("No .scl/.udt files found.", file=sys.stderr)
        return 1

    all_errors: list[str] = []
    for fpath in files:
        all_errors.extend(check_file(fpath))

    if all_errors:
        for err in all_errors:
            print(err, file=sys.stderr)
        print(f"\nFAILED: {len(all_errors)} violation(s) across {len(files)} file(s).", file=sys.stderr)
        return 1

    print(f"PASS: Checked {len(files)} SIMATIC SCL/UDT file(s) with 0 violations.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
