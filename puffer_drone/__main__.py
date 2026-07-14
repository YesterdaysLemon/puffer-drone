"""Command-line entry point for validation and report generation."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from .config import ConfigValidationError, validate_config
from .results import ReportError, generate_report


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate a drone config or report on a PufferLib 4.0 run.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    validate = commands.add_parser(
        "validate",
        help="validate PufferLib vectorization and training invariants",
    )
    validate.add_argument("ini", type=Path, help="path to the drone INI file")

    report = commands.add_parser(
        "report",
        help="create JSON, Markdown, and SVG artifacts from a training log",
    )
    report.add_argument("log_json", type=Path, help="PufferLib 4.0 log JSON")
    report.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="directory in which to write report artifacts",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "validate":
            normalized = validate_config(args.ini)
            print(f"valid: {args.ini}")
            print(json.dumps(normalized, indent=2, sort_keys=True))
            return 0

        artifacts = generate_report(args.log_json, args.output_dir)
        print(f"report written to {args.output_dir}")
        for name, path in artifacts.items():
            print(f"{name}: {path}")
        return 0
    except (ConfigValidationError, ReportError) as exc:
        print(exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
