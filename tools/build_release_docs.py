#!/usr/bin/env python3
"""
Builds shippable release artifacts for the LProto SIMATIC S7-1500 library:
  1. dist/LProto_<version>_Sources.zip       — TIA Portal import-ready .udt/.scl + examples
  2. dist/LProto_<version>_Manual.pdf        — Complete offline engineering manual (PDF)
  3. dist/LProto_<version>_TIA_UserDoc.zip   — Native TIA Portal Shift+F1 UserDocumentation bundle

Requires:
  pip install markdown weasyprint
  npm install -g @mermaid-js/mermaid-cli   (for rendering Mermaid diagrams into PDFs)

Usage:
  python3 tools/build_release_docs.py --version v0.1.0 [--require-mermaid]
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import pathlib
import re
import shutil
import subprocess
import sys
import zipfile

import markdown
import weasyprint

from generate_docs import BlockDoc, collect_blocks, render_block_md

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS_ROOT = REPO_ROOT / "docs"
DIST_ROOT = REPO_ROOT / "dist"
MERMAID_CACHE = DIST_ROOT / "_mermaid_cache"

MERMAID_BLOCK_RE = re.compile(r"```mermaid\s*\n(.*?)\n```", re.S)

PDF_CSS = """
@page {
  size: A4;
  margin: 20mm 18mm 20mm 18mm;
  @top-right {
    content: "simatic-protobuf (LProto) — S7-1500 Library Documentation";
    font-family: sans-serif;
    font-size: 8pt;
    color: #5f6368;
  }
  @bottom-left {
    content: "MIT License — Lasse Hamer Hedeby";
    font-family: sans-serif;
    font-size: 8pt;
    color: #5f6368;
  }
  @bottom-right {
    content: "Page " counter(page) " of " counter(pages);
    font-family: sans-serif;
    font-size: 8pt;
    color: #5f6368;
  }
}
@page :first {
  @top-right { content: normal; }
}
body {
  font-family: "DejaVu Sans", Arial, Helvetica, sans-serif;
  font-size: 9.5pt;
  line-height: 1.48;
  color: #1f2328;
}
h1 {
  font-size: 18pt;
  color: #00646e;
  border-bottom: 2px solid #009999;
  padding-bottom: 4pt;
  margin-top: 0;
  page-break-after: avoid;
}
h2 {
  font-size: 13pt;
  color: #004d55;
  margin-top: 14pt;
  margin-bottom: 6pt;
  page-break-after: avoid;
}
h3 {
  font-size: 10.5pt;
  color: #24292f;
  margin-top: 10pt;
  page-break-after: avoid;
}
blockquote {
  border-left: 3pt solid #009999;
  background: #f0fafa;
  margin: 8pt 0;
  padding: 6pt 10pt;
  color: #1f2328;
}
table {
  border-collapse: collapse;
  width: 100%;
  margin: 8pt 0 12pt 0;
  font-size: 8.5pt;
}
th, td {
  border: 1px solid #d0d7de;
  padding: 4pt 6pt;
  text-align: left;
  vertical-align: top;
}
th {
  background: #eef6f6;
  color: #004d55;
  font-weight: bold;
}
tr {
  page-break-inside: avoid;
}
code {
  font-family: "DejaVu Sans Mono", monospace;
  font-size: 8.5pt;
  background: #f6f8fa;
  padding: 1pt 3pt;
  border-radius: 2pt;
}
h1 code, h2 code, h3 code {
  font-size: inherit;
  background: transparent;
  padding: 0;
}
pre {
  background: #f6f8fa;
  border: 1px solid #d0d7de;
  border-radius: 3pt;
  padding: 7pt 9pt;
  overflow-wrap: break-word;
  white-space: pre-wrap;
  font-size: 7.8pt;
  line-height: 1.38;
  page-break-inside: avoid;
}
pre code {
  background: transparent;
  padding: 0;
}
.diagram {
  text-align: center;
  margin: 10pt 0 14pt 0;
  page-break-inside: avoid;
}
.diagram img,
p > img {
  max-width: 100%;
  max-height: 185mm;
  height: auto;
  display: block;
  margin: 8pt auto 12pt auto;
  border: 1px solid #e5eaee;
  border-radius: 3pt;
  padding: 4pt;
  background: #ffffff;
}
.cover {
  text-align: left;
  padding-top: 28mm;
  page-break-after: always;
}
.cover-logo {
  width: 34mm;
  height: 34mm;
  display: block;
  margin-bottom: 10mm;
}
.cover-badge {
  display: inline-block;
  background: #009999;
  color: #ffffff;
  font-weight: bold;
  font-size: 9pt;
  padding: 3pt 8pt;
  border-radius: 2pt;
  letter-spacing: 0.5pt;
}
.cover h1 {
  font-size: 28pt;
  border: none;
  margin: 14pt 0 6pt 0;
  color: #004d55;
}
.cover-sub {
  font-size: 13pt;
  color: #424a53;
  margin-bottom: 24pt;
}
.cover-meta {
  border-top: 1px solid #d0d7de;
  padding-top: 12pt;
  font-size: 9.5pt;
  color: #424a53;
}
.section-break {
  page-break-before: always;
}
"""

TIA_HELP_README = """TIA Portal Native Shift+F1 Help Installation (LProto)
======================================================

Option 1 — Single TIA Portal Project:
  Copy the 'UserFiles' folder directly into your TIA Portal project root
  (the same folder containing your .apXX project file).

Option 2 — Central Directory Across All Projects:
  1. Copy 'UserFiles/UserDocumentation' to a shared local or network folder.
  2. In TIA Portal, open: Options -> Settings -> General -> User documentation.
  3. Enable 'Search for user-defined documentation in a central directory'
     and select that folder.

Usage:
  Select any LProto_* block or library type in TIA Portal and press Shift+F1
  to open its corresponding PDF reference directly.
"""


def write_puppeteer_config() -> pathlib.Path:
    MERMAID_CACHE.mkdir(parents=True, exist_ok=True)
    cfg_path = MERMAID_CACHE / "puppeteer-config.json"
    cfg: dict[str, object] = {
        "args": ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"],
    }
    for candidate in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"):
        if pathlib.Path(candidate).exists():
            cfg["executablePath"] = candidate
            break
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return cfg_path


def render_mermaid_png(mermaid_src: str, require_mermaid: bool) -> pathlib.Path | None:
    mmdc = shutil.which("mmdc")
    if not mmdc:
        if require_mermaid:
            raise RuntimeError("mmdc (mermaid-cli) not found on PATH; cannot render Mermaid diagrams.")
        print("Warning: mmdc not found; leaving Mermaid diagram as raw text.", file=sys.stderr)
        return None

    MERMAID_CACHE.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(mermaid_src.encode("utf-8")).hexdigest()[:12]
    mmd_path = MERMAID_CACHE / f"diagram_{digest}.mmd"
    png_path = MERMAID_CACHE / f"diagram_{digest}.png"

    if not png_path.exists():
        mmd_path.write_text(mermaid_src.strip() + "\n", encoding="utf-8")
        cfg_path = write_puppeteer_config()
        cmd = [
            mmdc,
            "-i", str(mmd_path),
            "-o", str(png_path),
            "-p", str(cfg_path),
            "-s", "3",
            "-b", "white",
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0 or not png_path.exists():
            raise RuntimeError(
                f"Failed to render Mermaid diagram ({mmd_path.name}):\n{result.stdout}\n{result.stderr}"
            )
    return png_path


def preprocess_mermaid(md_text: str, require_mermaid: bool) -> str:
    def _replace(match: re.Match[str]) -> str:
        png = render_mermaid_png(match.group(1), require_mermaid)
        if png is None:
            return match.group(0)
        return f'\n<div class="diagram"><img src="{png.resolve().as_uri()}" alt="Architecture Diagram" /></div>\n'

    return MERMAID_BLOCK_RE.sub(_replace, md_text)


def resolve_schematic_images(md_text: str) -> str:
    """Resolve relative ../assets/schematics/<Name>.svg links to absolute file:// URIs for WeasyPrint."""
    def _repl(match: re.Match[str]) -> str:
        alt_text, rel_path = match.group(1), match.group(2)
        svg_path = (DOCS_ROOT / "reference" / "assets" / "schematics" / pathlib.Path(rel_path).name).resolve()
        if svg_path.exists():
            return f"![{alt_text}]({svg_path.as_uri()})"
        return match.group(0)

    return re.sub(r"!\[([^\]]*)\]\((\.\./assets/schematics/[^)]+\.svg)\)", _repl, md_text)


def md_to_html(md_text: str, require_mermaid: bool = False) -> str:
    cleaned = re.sub(r"<!--.*?-->", "", md_text, flags=re.S)
    cleaned = preprocess_mermaid(cleaned, require_mermaid)
    cleaned = resolve_schematic_images(cleaned)
    return markdown.markdown(
        cleaned,
        extensions=["tables", "fenced_code", "toc", "sane_lists"],
        tab_length=2,
    )


def render_pdf(html_body: str, output_path: pathlib.Path, title: str) -> None:
    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{html.escape(title)}</title>
  <style>{PDF_CSS}</style>
</head>
<body>
{html_body}
</body>
</html>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    weasyprint.HTML(string=full_html, base_url=str(REPO_ROOT)).write_pdf(str(output_path))


def build_manual_pdf(version: str, docs: list[BlockDoc], out_pdf: pathlib.Path, require_mermaid: bool) -> None:
    narrative_pages = [
        DOCS_ROOT / "index.md",
        DOCS_ROOT / "getting-started.md",
        DOCS_ROOT / "guides" / "wire-format.md",
        DOCS_ROOT / "guides" / "embedded-messages.md",
        DOCS_ROOT / "guides" / "unit-testing.md",
        DOCS_ROOT / "examples" / "telemetry-walkthrough.md",
        DOCS_ROOT / "reference" / "status-codes.md",
    ]

    logo_path = DOCS_ROOT / "assets" / "logo.png"
    logo_tag = (
        f'<img class="cover-logo" src="{logo_path.resolve().as_uri()}" alt="LProto Logo" />'
        if logo_path.exists()
        else ""
    )

    parts = [
        f"""<div class="cover">
  {logo_tag}
  <span class="cover-badge">SIEMENS SIMATIC S7-1500 SCL LIBRARY</span>
  <h1>simatic-protobuf (LProto)</h1>
  <div class="cover-sub">Deterministic Protocol Buffers (proto3) Encoder &amp; Decoder</div>
  <div class="cover-meta">
    <strong>Version:</strong> {html.escape(version)}<br/>
    <strong>Target Platform:</strong> SIMATIC S7-1500 (TIA Portal, Optimized Access, IEC Check)<br/>
    <strong>Standards:</strong> Siemens PLC Programming Style Guide V2.1.0 &amp; <a href="https://github.com/LasseHedeby/siemens-simatic-agentic-skills/blob/main/docs/Clean-Code.md">SIMATIC PLC Clean Code Guidelines V1.1</a> (CC001–CC032)<br/>
    <strong>License:</strong> MIT License (Copyright &copy; 2026 Lasse Hamer Hedeby)<br/>
    <strong>Repository:</strong> https://github.com/LasseHedeby/simatic-protobuf
  </div>
</div>"""
    ]

    for page in narrative_pages:
        if page.exists():
            html_chunk = md_to_html(page.read_text(encoding="utf-8"), require_mermaid=require_mermaid)
            parts.append(f'<div class="section-break">{html_chunk}</div>')

    for doc in docs:
        html_chunk = md_to_html(render_block_md(doc), require_mermaid=require_mermaid)
        parts.append(f'<div class="section-break">{html_chunk}</div>')

    render_pdf("\n".join(parts), out_pdf, f"simatic-protobuf (LProto) Manual {version}")


def build_tia_userdoc_zip(version: str, docs: list[BlockDoc], out_zip: pathlib.Path, require_mermaid: bool) -> None:
    staging = DIST_ROOT / "_tia_userdoc_staging"
    base = staging / "UserFiles" / "UserDocumentation" / "en-US"

    category_map = {
        "FUNCTION_BLOCK": "Function Blocks",
        "FUNCTION": "Functions",
    }

    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("README_TIA_HELP.txt", TIA_HELP_README)
        for doc in docs:
            pdf_tmp = base / "_tmp" / f"{doc.name}.pdf"
            render_pdf(
                md_to_html(render_block_md(doc), require_mermaid=require_mermaid),
                pdf_tmp,
                f"{doc.name} ({version})",
            )
            pdf_bytes = pdf_tmp.read_bytes()

            # Always ship under Library Types (for TIA Global Libraries .al*/.zal*)
            zf.writestr(f"UserFiles/UserDocumentation/en-US/Library Types/{doc.name}.pdf", pdf_bytes)

            # Also ship under project object category (for imported project blocks)
            if doc.kind in category_map:
                cat_dir = category_map[doc.kind]
                zf.writestr(f"UserFiles/UserDocumentation/en-US/{cat_dir}/{doc.name}.pdf", pdf_bytes)


def build_sources_zip(out_zip: pathlib.Path) -> None:
    include_paths = [
        REPO_ROOT / "LICENSE",
        REPO_ROOT / "README.md",
        REPO_ROOT / "CHANGELOG.md",
    ]
    include_dirs = [
        REPO_ROOT / "src" / "LProto",
        REPO_ROOT / "examples",
    ]
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fpath in include_paths:
            if fpath.exists():
                zf.write(fpath, fpath.relative_to(REPO_ROOT).as_posix())
        for dpath in include_dirs:
            for child in sorted(dpath.rglob("*")):
                if child.is_file():
                    zf.write(child, child.relative_to(REPO_ROOT).as_posix())


def main() -> int:
    parser = argparse.ArgumentParser(description="Build LProto release documentation artifacts.")
    parser.add_argument("--version", default="v0.1.0", help="Release version tag (e.g. v0.1.0)")
    parser.add_argument(
        "--require-mermaid",
        action="store_true",
        help="Fail if mmdc is unavailable instead of falling back to raw Mermaid text.",
    )
    args = parser.parse_args()

    version = args.version
    DIST_ROOT.mkdir(parents=True, exist_ok=True)
    docs = collect_blocks()

    sources_zip = DIST_ROOT / f"LProto_{version}_Sources.zip"
    manual_pdf = DIST_ROOT / f"LProto_{version}_Manual.pdf"
    tia_zip = DIST_ROOT / f"LProto_{version}_TIA_UserDoc.zip"

    build_sources_zip(sources_zip)
    print(f"Built {sources_zip.relative_to(REPO_ROOT)}")

    build_manual_pdf(version, docs, manual_pdf, require_mermaid=args.require_mermaid)
    print(f"Built {manual_pdf.relative_to(REPO_ROOT)}")

    build_tia_userdoc_zip(version, docs, tia_zip, require_mermaid=args.require_mermaid)
    print(f"Built {tia_zip.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
