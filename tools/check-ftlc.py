#!/usr/bin/env python3
"""Compare the pinned compiler with upstream HEAD without fetching or updating it."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = "https://github.com/rysana-os/ftlc"


def check(remote):
    pin = (ROOT / "ftlc.rev").read_text().strip()
    if not re.fullmatch("[0-9a-f]{40}", pin):
        raise ValueError("invalid ftlc.rev")
    output = subprocess.run(
        ["git", "ls-remote", "--symref", "--", remote, "HEAD"],
        text=True,
        capture_output=True,
        timeout=30,
    )
    if output.returncode:
        raise ValueError(output.stderr.strip() or "git ls-remote failed")
    head = re.search(r"^([0-9a-f]{40})\tHEAD$", output.stdout, re.M)
    ref = re.search(r"^ref: refs/heads/(.+)\tHEAD$", output.stdout, re.M)
    if not head:
        raise ValueError("no valid HEAD in the FTLC repository")
    return dict(
        pinned=pin, head=head[1], branch=ref[1] if ref else None, changed=pin != head[1]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--local", type=Path, help="check a local FTLC checkout instead of GitHub"
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()
    try:
        info = check(str(args.local.resolve()) if args.local else UPSTREAM + ".git")
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"FTLC check failed: {exc}", file=sys.stderr)
        return 2
    if info["changed"] and not args.local:
        info["compare"] = f"{UPSTREAM}/compare/{info['pinned']}...{info['head']}"
    if args.json:
        print(json.dumps(info, sort_keys=True))
    else:
        print("IR960 pin:", info["pinned"])
        print(
            "Local" if args.local else "Upstream",
            info["branch"] or "HEAD",
            info["head"],
        )
        print(
            "Different revision. Review before changing the pin."
            if info["changed"]
            else "Revisions match."
        )
        if "compare" in info:
            print(info["compare"])
    return int(info["changed"])


if __name__ == "__main__":
    sys.exit(main())
