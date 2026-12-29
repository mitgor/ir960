#!/usr/bin/env python3
"""Compile selected freestanding C exports to i960 assembly on stdout."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FRONT = ROOT / "build/ir960-front"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--native", action="store_true", help="run a native Linux exporter"
    )
    parser.add_argument(
        "--save-ir", type=Path, help="retain the FTLC dump for inspection"
    )
    parser.add_argument(
        "--jt", action="store_true", help="use experimental 80960JT speed policies"
    )
    parser.add_argument(
        "--jt-next", action="store_true", help="enable the next JT passes"
    )
    parser.add_argument("--profile", type=Path, help="JT branch counts JSON")
    parser.add_argument("source", type=Path)
    parser.add_argument("exports", nargs="+", help="name:signature as in ir960.py")
    args = parser.parse_args()
    backend = []
    if args.jt_next:
        backend.append("--jt-next")
    elif args.jt:
        backend.append("--jt")
    if args.profile:
        if not (args.jt or args.jt_next):
            parser.error("--profile requires --jt")
        backend.extend(["--profile", args.profile])
    if not FRONT.is_file():
        parser.error("build the exporter with tools/build-frontend.sh first")
    source = args.source.resolve(strict=True)
    flags = []
    for spec in args.exports:
        if not re.fullmatch(r"[a-zA-Z_]\w*:[ip]{0,8}(?:->p)?", spec):
            parser.error(f"invalid export {spec!r}")
        flags.append("-Wl,--export=" + spec.split(":")[0])
    env = dict(
        os.environ, FTLC_NOCACHE="1", IR960_UNROLL=os.getenv("IR960_UNROLL", "a")
    )
    if args.native:
        cmd, path = [str(FRONT)], str(source)
    else:
        cmd = [
            "docker",
            "run",
            "--rm",
            "--network",
            "none",
            "--pull",
            "never",
            "-e",
            "FTLC_NOCACHE",
            "-e",
            "IR960_UNROLL",
            "-v",
            f"{FRONT}:/front:ro",
            "-v",
            f"{source.parent}:/input:ro",
            "-w",
            "/tmp",
            "alpine:3.22",
            "/front",
        ]
        path = "/input/" + source.name
    cmd.extend(["-O2", "--emit-ir", "-mexec-model=reactor", *flags, path])
    with tempfile.TemporaryDirectory() as tmp:
        ir = Path(tmp) / "export.ir"
        with ir.open("wb") as stream:
            subprocess.run(cmd, env=env, stdout=stream, check=True)
        if args.save_ir:
            with args.save_ir.open("xb") as saved:
                saved.write(ir.read_bytes())
        return subprocess.call(
            [sys.executable, ROOT / "ir960.py", *backend, ir, *args.exports]
        )


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
