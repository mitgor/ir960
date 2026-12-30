"""Plan JT object order from a GNU ld map and an executed instruction-line trace."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile


def objects(link_map, cwd):
    text = link_map.read_text()
    inputs = re.findall(r"^LOAD (.+)$", text, re.M)
    rows = re.findall(r"^ \.text\s+(0x\w+)\s+(0x\w+) (\S+)$", text, re.M)
    names = [row[2] for row in rows]
    if not 3 <= len(rows) <= 4096 or names != inputs or len(set(names)) != len(names):
        raise ValueError("need unique input objects in link order with one .text each")
    for addr, size, name in rows:
        if not re.fullmatch(r"[a-zA-Z0-9_./+-]+", name) or name.startswith("-"):
            raise ValueError("unsupported response-file path")
        data = (cwd / name).read_bytes()
        if (
            len(data) < 52
            or data[:6] != b"\x7fELF\1\1"
            or struct.unpack_from("<HH", data, 16) != (1, 19)
        ):
            raise ValueError(f"{name}: expected an i960 ELF32 relocatable object")
        off = struct.unpack_from("<I", data, 32)[0]
        stride, num = struct.unpack_from("<HH", data, 46)
        if stride != 40 or off + num * stride > len(data):
            raise ValueError(f"{name}: invalid section table")
        headers = [
            struct.unpack_from("<10I", data, off + i * stride) for i in range(num)
        ]
        code = [h for h in headers if h[2] & 4]
        if len(code) != 1 or code[0][1] != 1 or not code[0][2] & 2:
            raise ValueError(f"{name}: expected one allocatable executable section")
        section = code[0]
        length, alignment = section[5], section[8]
        if (
            not length
            or section[4] + length > len(data)
            or length != int(size, 16)
            or length % 16
            or int(addr, 16) % 16
            or alignment < 16
            or alignment & (alignment - 1)
        ):
            raise ValueError(f"{name}: expected whole aligned 16-byte lines")
        yield name, int(addr, 16) // 16, length // 16, alignment // 16


def plan(rows, trace, rounds, solver, seed=960):
    if not 0 <= rounds <= 100000 or sys.byteorder != "little":
        raise ValueError("need a little-endian host and 0..100000 iterations")
    header = f"{len(rows)} {rounds}\n" + "".join(
        f"{start} {size} {align}\n" for _, start, size, align in rows
    )
    # The trace contains guest instruction line numbers relative to .text.
    result = subprocess.run(
        [solver, str(seed)],
        input=header.encode() + trace,
        capture_output=True,
        check=True,
    )
    before, after, span, *order = map(int, result.stdout.split())
    if sorted(order) != list(range(len(rows))) or order[0] != 0 or after > before:
        raise ValueError("invalid placement")
    return dict(
        iterations=rounds,
        line_references=len(trace) // 4,
        original_misses=before,
        predicted_misses=after,
        span_bytes=span * 16,
        order=[rows[i][0] for i in order],
    )


def search_orders(rows, trace, rounds, solver, starts):
    """Use a stable seed order, including for ties across worker threads."""
    if not 1 <= starts <= 64:
        raise ValueError("need 1..64 starts")

    def search(seed):
        return plan(rows, trace, rounds, solver, seed)

    if starts == 1:
        return search(960)
    with ThreadPoolExecutor(max_workers=min(6, starts)) as pool:
        plans = list(pool.map(search, range(960, 960 + starts)))
    best = min(
        range(starts),
        key=lambda i: (plans[i]["predicted_misses"], plans[i]["span_bytes"]),
    )
    return dict(
        plans[best], seed=960 + best, scores=[p["predicted_misses"] for p in plans]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("map", type=Path)
    parser.add_argument(
        "trace", type=Path, help="little-endian uint32 line indices relative to text"
    )
    parser.add_argument("output", type=Path, help="linker response file")
    parser.add_argument(
        "--cwd", type=Path, default=Path.cwd(), help="original linker directory"
    )
    parser.add_argument("--rounds", type=int, default=2400)
    parser.add_argument(
        "--starts",
        type=int,
        default=1,
        help="independent deterministic searches (1..64)",
    )
    args = parser.parse_args()
    if not 1 <= args.starts <= 64:
        parser.error("--starts must be in 1..64")
    rows = list(objects(args.map, args.cwd))
    with tempfile.TemporaryDirectory() as temp:
        solver = Path(temp) / "order"
        subprocess.run(
            [
                "c++",
                "-std=c++17",
                "-O3",
                Path(__file__).with_suffix(".cpp"),
                "-o",
                solver,
            ],
            check=True,
        )
        trace = args.trace.read_bytes()
        result = search_orders(rows, trace, args.rounds, solver, args.starts)
    args.output.write_text("\n".join(result["order"]) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
