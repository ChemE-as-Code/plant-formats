"""``plant-formats``: validate shared files and write the JSON Schemas and PaC overlays."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, ifcx, overlay, schema
from .validate import validate_file


def _validate(args: argparse.Namespace) -> int:
    findings = [f for path in args.files for f in validate_file(path)]
    for finding in findings:
        print(finding)
    errors = sum(f.level == "error" for f in findings)
    warnings = sum(f.level == "warning" for f in findings)
    print(f"{len(args.files)} file(s): {errors} error(s), {warnings} warning(s)", file=sys.stderr)
    return 1 if errors or (args.strict and warnings) else 0


def _schema(args: argparse.Namespace) -> int:
    directory = Path(args.out)
    if args.check:
        stale = schema.stale(directory)
        for file in stale:
            print(f"{directory / file}: out of date; run plant-formats schema --out {directory}")
        return 1 if stale else 0
    for path in schema.write(directory):
        print(path)
    return 0


def _overlay(args: argparse.Namespace) -> int:
    directory = Path(args.out)
    if args.check:
        stale = overlay.stale(directory)
        for file in stale:
            print(f"{directory / file}: out of date; run plant-formats overlay --out {directory}")
        return 1 if stale else 0
    for path in overlay.write(directory):
        print(path)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="plant-formats", description=__doc__)
    parser.add_argument("--version", action="version", version=f"plant-formats {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    v = sub.add_parser("validate", help="validate shared files; exit 1 on an error")
    v.add_argument("files", nargs="+")
    v.add_argument("--strict", action="store_true", help="also exit 1 on a warning")
    v.set_defaults(run=_validate)
    s = sub.add_parser("schema", help="write the JSON Schemas generated from the models")
    s.add_argument("--out", default="schemas")
    s.add_argument("--check", action="store_true", help="exit 1 if the files differ from the models")
    s.set_defaults(run=_schema)
    o = sub.add_parser("overlay", help="write Plant as Code's format overlays generated from the models")
    o.add_argument("--out", default="overlays")
    o.add_argument("--check", action="store_true", help="exit 1 if the files differ from the models")
    o.set_defaults(run=_overlay)
    x = sub.add_parser("ifcx", help="check IFCX files, write IFCX from a layout, write the pac:: namespace", add_help=False)
    x.add_argument("rest", nargs=argparse.REMAINDER)
    x.set_defaults(run=lambda a: ifcx.main(a.rest or ["--help"]))
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    raise SystemExit(main())
