"""Command line: validate, build and monitor."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from . import monitor, site
from .entries import entry_paths, load_entry, load_schema, validate_all


def validate(root: Path) -> bool:
    count = failed = 0
    for path, report in validate_all(root):
        count += 1
        failed += bool(report.errors)
        name = path.relative_to(root)
        print(f"{'FAIL' if report.errors else 'ok':4} {name}")
        for message in report.errors:
            print(f"     error: {message}")
        for message in report.warnings:
            print(f"     warning: {message}")
    if not count:
        print("No entries found. Run this from the repository, or pass --root.")
        return False
    print(f"{count} entries, {failed} with errors")
    return not failed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="openprocedures", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository folder")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validate", help="check every entry")
    build = commands.add_parser("build", help="build the website and the JSON API")
    build.add_argument("--out", type=Path, default=Path("dist"))
    watch = commands.add_parser("monitor", help="look for changes in the official pages")
    watch.add_argument("--state", type=Path, default=Path("monitor/state.json"))
    watch.add_argument("--report", type=Path, help="write a Markdown report here if a page changed")
    args = parser.parse_args(argv)
    root = args.root.resolve()

    if not validate(root):
        return 1
    if args.command == "validate":
        return 0
    entries = [load_entry(path) for path in entry_paths(root)]

    if args.command == "build":
        site.build(entries, load_schema(root), args.out)
        print(f"Built {len(entries)} entries in {args.out}")
        return 0

    results, state = monitor.check(entries, monitor.load_state(args.state), date.today())
    for result in results:
        print(f"{result.status:12} {result.url} {result.detail}".rstrip())
    monitor.save_state(args.state, state)
    if args.report and any(r.status == "changed" for r in results):
        args.report.write_text(monitor.markdown_report(results), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
