#!/usr/bin/env python3
"""dev3-spec-dashboard: render a Dev3 spec (`artifacts/NNN-<slug>/00-specify.md`) as a one-page HTML dashboard.

Usage:
  spec_dashboard.py SPEC -o OUT.html            generate once and print what was parsed
  spec_dashboard.py SPEC -o OUT.html --watch    generate, then regenerate on every change
  spec_dashboard.py SPEC -o OUT.html --status   say whether a watcher is running for OUT

The output is deterministic: the same spec always gives the same bytes.
Needs only the Python 3.9+ standard library.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from specdash.build import generate, running_watcher, watch  # noqa: E402
from specdash.review import digest  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="dev3-spec-dashboard: render a Dev3 spec's sub-features and Build Status as one HTML page.")
    parser.add_argument("spec", type=Path, help="path to 00-specify.md")
    parser.add_argument("-o", "--out", type=Path, required=True, help="HTML file to write")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--watch", action="store_true", help="keep running and regenerate when the spec changes")
    mode.add_argument("--status", action="store_true", help="print the PID of a watcher for OUT, exit 1 if none")
    parser.add_argument("--interval", type=float, default=1.0, help="seconds between checks in --watch (default 1)")
    parser.add_argument("--give-up-after", type=float, default=300.0,
                        help="in --watch, stop once the spec has been missing this many seconds (default 300)")
    args = parser.parse_args(argv)
    out = args.out.expanduser().resolve()

    if args.status:
        pid = running_watcher(out)
        print(f"watching (pid {pid})" if pid else "not watching")
        return 0 if pid else 1

    spec = args.spec.expanduser().resolve()
    if args.watch:
        return watch(spec, out, args.interval, args.give_up_after)
    if not spec.is_file():
        print(f"dev3-spec-dashboard: spec not found: {spec}", file=sys.stderr)
        return 1
    changed, parsed = generate(spec, out)
    print(f"{'wrote' if changed else 'unchanged'} {out}")
    print("\n".join(digest(parsed)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
