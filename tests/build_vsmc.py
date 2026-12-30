#!/usr/bin/env python3
"""Build tests/artifacts/lproto_test.vsmc.zip via TiaUnitTest's TIA Portal Openness BuildService.

Uploads all LProto UDT/SCL sources, ExampleTelemetryCodec, and the disposable
LProtoTestHarness / LProtoTestControl / Main OB1 sources in exact topological
dependency order so TIA Portal V20/V21 Openness compiles and downloads cleanly
to S7-PLCSIM Advanced V8.0+.

Usage:
    export TIAUT_AGENT="tia-agent.example.local:50051"
    export TIAUT_AUTH_TOKEN="<strong-auth-token>"
    export TIAUT_TLS_CA="./certs/agent-ca.pem"

    python3 tests/build_vsmc.py --template Empty_S7_1500
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from tiaut.client.session import AgentClient
from tiaut.client.types import CpuType
from tiaut.proto.tiaut.v1 import sim_agent_pb2 as pb

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "artifacts" / "lproto_test.vsmc.zip"

# Strict topological import order for TIA Portal Openness GenerateBlocksFromSource
ORDERED_SOURCES: list[tuple[str, int]] = [
    # 1. PLC Data Types (UDTs)
    ("src/LProto/01_Types/LProto_typeDiagnostics.udt", 0),
    ("src/LProto/01_Types/LProto_typeField.udt", 0),
    # 2. Leaf Encoder FCs
    ("src/LProto/02_Encoder/LProto_ConvertZigZag.scl", 10),
    ("src/LProto/02_Encoder/LProto_EncodeVarint.scl", 10),
    ("src/LProto/02_Encoder/LProto_EncodeFixed32.scl", 10),
    ("src/LProto/02_Encoder/LProto_EncodeFixed64.scl", 10),
    # 3. Composite Encoder FCs & FB
    ("src/LProto/02_Encoder/LProto_EncodeString.scl", 12),
    ("src/LProto/02_Encoder/LProto_EncodeBytes.scl", 12),
    ("src/LProto/02_Encoder/LProto_EncodeField.scl", 14),
    ("src/LProto/02_Encoder/LProto_EncodeMessage.scl", 16),
    # 4. Leaf Decoder FCs
    ("src/LProto/03_Decoder/LProto_ConvertUnZigZag.scl", 20),
    ("src/LProto/03_Decoder/LProto_DecodeVarint.scl", 20),
    ("src/LProto/03_Decoder/LProto_DecodeFixed32.scl", 20),
    ("src/LProto/03_Decoder/LProto_DecodeFixed64.scl", 20),
    ("src/LProto/03_Decoder/LProto_FindFieldIndex.scl", 20),
    # 5. Composite Decoder FCs & FB
    ("src/LProto/03_Decoder/LProto_DecodeBytes.scl", 22),
    ("src/LProto/03_Decoder/LProto_DecodeString.scl", 24),
    ("src/LProto/03_Decoder/LProto_SkipUnknownField.scl", 24),
    ("src/LProto/03_Decoder/LProto_DecodeField.scl", 26),
    ("src/LProto/03_Decoder/LProto_DecodeMessage.scl", 28),
    # 6. Example Nested Sub-Message FB
    ("examples/ExampleTelemetryCodec.scl", 30),
    # 7. Disposable TiaUnitTest Harness (Control DB -> Harness FB -> Instance DB -> OB1)
    ("tests/harness/LProtoTestControl.db", 40),
    ("tests/harness/LProtoTestHarness.scl", 50),
    ("tests/harness/InstLProtoTestHarness.db", 60),
    ("tests/harness/LProtoTestMain.scl", 70),
]


def load_ordered_sources(repo_root: Path = REPO_ROOT) -> list[tuple[str, bytes, int]]:
    bundled: list[tuple[str, bytes, int]] = []
    for rel_path, order in ORDERED_SOURCES:
        full_path = repo_root / rel_path
        if not full_path.is_file():
            raise FileNotFoundError(f"Required source file missing: {full_path}")
        bundled.append((full_path.name, full_path.read_bytes(), order))
    return bundled


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build the LProto TiaUnitTest .vsmc.zip snapshot via TIA Portal Openness."
    )
    parser.add_argument(
        "--template",
        "-t",
        required=True,
        help="Whitelisted TIA Portal template ID on the Windows Agent (e.g. Empty_S7_1500).",
    )
    parser.add_argument(
        "--agent",
        "-a",
        default=os.environ.get("TIAUT_AGENT", ""),
        help="TiaUnitTest Agent gRPC address (default: $TIAUT_AGENT).",
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("TIAUT_AUTH_TOKEN", ""),
        help="Bearer auth token (default: $TIAUT_AUTH_TOKEN).",
    )
    parser.add_argument(
        "--tls-ca",
        default=os.environ.get("TIAUT_TLS_CA", ""),
        help="PEM CA/server cert path for TLS (default: $TIAUT_TLS_CA).",
    )
    parser.add_argument(
        "--cpu",
        choices=[c.value for c in CpuType],
        default=CpuType.S7_1500.value,
        help="Target CPU family (default: S7_1500).",
    )
    parser.add_argument(
        "--plc-name",
        default="",
        help="Optional PLC name inside the template project.",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Output .vsmc.zip path (default: {DEFAULT_OUTPUT}).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Bypass the Windows Agent build cache and force a fresh TIA Portal compile.",
    )
    args = parser.parse_args(argv)

    if not args.agent:
        print("Error: pass --agent <host:port> or set TIAUT_AGENT.", file=sys.stderr)
        return 2

    sources = load_ordered_sources()
    tls_ca = Path(args.tls_ca) if args.tls_ca else None
    token = args.token or None

    print(
        f"Building LProto VSMC via {args.agent} "
        f"(template={args.template}, cpu={args.cpu}, sources={len(sources)})..."
    )

    def _on_event(ev: pb.BuildEvent) -> None:
        phase = pb.BuildPhase.Name(ev.phase).replace("BUILD_PHASE_", "")
        if ev.message:
            print(f"  [{phase}] {ev.message}")
        for diag in ev.diagnostics:
            sev = pb.DiagnosticSeverity.Name(diag.severity).replace("DIAGNOSTIC_SEVERITY_", "")
            blk = f"{diag.block_name}: " if diag.block_name else ""
            print(f"    [{sev}] {blk}{diag.message}")

    with AgentClient(args.agent, auth_token=token, tls_ca_cert=tls_ca) as client:
        final = client.build_vsmc(
            template_id=args.template,
            sources=sources,
            cpu_type=args.cpu,
            plc_name=args.plc_name,
            force_rebuild=args.force,
            on_event=_on_event,
        )
        if not final.success:
            print(f"Build FAILED: {final.message}", file=sys.stderr)
            return 1

        cache_note = " (cache hit)" if final.cache_hit else ""
        print(
            f"VSMC ready{cache_note}: SHA-256={final.vsmc_sha256} "
            f"({final.vsmc_size_bytes / 1024.0:.1f} KB)"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        saved = client.download_artifact(final.vsmc_sha256, args.output)
        print(f"Saved VSMC archive -> {saved}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
