"""Choose a data-cache layout from (address, size, alignment, symbol) tuples.

The referenced objects must be private, independently movable and free of
aliases. Records are little-endian pairs of address (bit 31 means store)
and instruction PC. Objects outside the selected span stay fixed.
"""

from pathlib import Path
import subprocess
import sys
import tempfile


def solve(rows, refs, rounds=1800):
    if not 2 <= len(rows) <= 4096 or not 0 <= rounds <= 100000:
        raise ValueError("invalid number of objects or search rounds")
    if len(set(r[3] for r in rows)) != len(rows):
        raise ValueError("duplicate symbols")
    end = 0
    for start, size, alignment, name in rows:
        if start < end or size <= 0 or alignment not in (4, 16) or start % alignment:
            raise ValueError(f"{name}: invalid object range or alignment")
        end = start + size
        if end > 1 << 30:
            raise ValueError(f"{name}: address out of range")
    if not refs or len(refs) % 8:
        raise ValueError("need a nonempty trace of address and PC pairs")
    if sys.byteorder != "little":
        raise ValueError("need a little endian host")
    header = f"{len(rows)} {rounds}\n" + "".join(
        f"{a} {s} {align}\n" for a, s, align, _ in rows
    )
    output = replay(header.encode() + refs)
    rd, wr, size, rd2, wr2, size2, *order = map(int, output.split())
    assert (
        sorted(order) == list(range(len(rows)))
        and rd2 + wr2 <= rd + wr
        and size2 <= size
    )
    return dict(
        rounds=rounds,
        original=[rd, wr, size],
        predicted=[rd2, wr2, size2],
        order=[rows[i][3] for i in order],
    )


def replay(payload, *args):
    with tempfile.TemporaryDirectory() as tmp:
        solver = Path(tmp) / "order"
        subprocess.run(
            [
                "c++",
                "-std=c++17",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-O3",
                Path(__file__).with_suffix(".cpp"),
                "-o",
                solver,
            ],
            check=True,
        )
        result = subprocess.run(
            [solver, *args], input=payload, capture_output=True, check=True
        )
    return result.stdout


def slide(start, end, refs):
    """Choose line padding for a static range with room to move by up to 4080 bytes."""
    if start % 16 or not 0 <= start < end <= 0x40000000 - 4080:
        raise ValueError("invalid static range")
    if not refs or len(refs) % 8 or sys.byteorder != "little":
        raise ValueError("need a little-endian address/PC trace")
    header = f"1 0\n{start} {end - start} 16\n".encode()
    output = replay(header + refs, "--slide")
    rd, wr, initial, rd2, wr2, pad = map(int, output.split())
    assert initial == 0 and pad in range(0, 4096, 16) and rd2 + wr2 <= rd + wr
    return dict(
        start=start, end=end, original=[rd, wr], predicted=[rd2, wr2], padding=pad
    )
