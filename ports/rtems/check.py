"""Check the separated RTEMS function, link provenance and bounded kernel report."""

import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

from bench import DST, Image, blank

BASE = 0xC0710000
ENTRY = 0xFEFF0000
PRCB = 0xFEFFDD20


def expected_chain(count, stride, offset):
    """RTEMS overlays two sentinel nodes at 0 and 4 in its 12-byte header."""
    result = bytearray(blank)
    nodes = [DST + offset + i * stride for i in range(count)]
    chain = [DST, *nodes, DST + 4]
    struct.pack_into("<III", result, 16, chain[1], 0, chain[-2])
    for i, node in enumerate(nodes, 1):
        struct.pack_into("<II", result, 16 + node - DST, chain[i + 1], chain[i - 1])
    return result


def direct(out, variant):
    image = Image(variant, out)
    cases = 0
    for count in (*range(18), 31, 32, 33, 64, 127, 256):
        for stride in (8, 12, 16, 28, 64):
            for offset in (32, 36):
                image.execute(
                    "_Chain_Initialize",
                    [DST, DST + offset, count, stride],
                    None,
                    expected_chain(count, stride, offset),
                )
                cases += 1
    return cases


def symbol(file, name):
    hits = [
        int(p[0], 16)
        for p in map(str.split, file.read_text().splitlines())
        if len(p) == 3 and p[2] == name
    ]
    if len(hits) != 1:
        raise ValueError(f"{file}: expected one {name}")
    return hits[0]


def run_board(emu, boot, payload, stop, *, max_steps=3000000):
    if not payload or len(payload) % 4 or len(payload) > 0x7F000 or len(boot) > 4096:
        raise ValueError("invalid bounded payload or reset stub")
    rom = bytearray(1 << 20)
    rom[: len(payload)] = payload
    rom[0xF0000 : 0xF0000 + len(boot)] = boot
    struct.pack_into("<I", rom, 0xF1000, len(payload))
    struct.pack_into("<III", rom, 0xFFF40, ENTRY, PRCB, (-ENTRY - PRCB) & 0xFFFFFFFF)
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "probe.rom"
        path.write_bytes(rom)
        proc = subprocess.run(
            [emu, path, str(max_steps), "--strict", "--quiet-trace"],
            capture_output=True,
            text=True,
            timeout=60,
        )
    stops = re.findall(
        r"^stop cycle=\d+ reason=self-loop ip=([0-9a-f]+)$", proc.stdout, re.M
    )
    if proc.returncode != 1 or stops != [f"{stop:08x}"]:
        raise ValueError(proc.stdout + proc.stderr)
    return proc.stdout


def check_report(log, bss_end, extra=(0, 0, 0, 0)):
    reports = re.findall(r"^checkpoint native-report (.+)$", log, re.M)
    expected = (
        [0] * 4
        + [0x4D455452, 0x01960466, 0x46600006, 1, 5, 11, bss_end, 0x1600A001]
        + list(extra)
    )
    if len(reports) != 1 or [int(x, 16) for x in reports[0].split()] != expected:
        raise ValueError(f"unexpected RTEMS report: {reports}")


def verify(out, emu):
    boot = (out / "boot.bin").read_bytes()
    park = symbol(out / "boot.sym", "park")
    data = {}
    for variant, name, suffix in (
        ("gcc", "accele160/kernel", ".symbols"),
        ("ir960", "mixed", ".sym"),
    ):
        path = out / name
        syms = path.with_suffix(suffix)
        payload = path.with_suffix(".bin").read_bytes()
        entry = symbol(syms, "__Chain_Initialize")
        end = symbol(syms, "__bss_end")
        if symbol(syms, "_start") != BASE or end + 4 != BASE + len(payload):
            raise ValueError("unexpected kernel layout")
        if variant == "ir960":
            match = re.search(
                r"^ \.text\s+(0x\w+)\s+0x\w+ chain\.o$",
                (out / "mixed.map").read_text(),
                re.M,
            )
            if not match or int(match[1], 16) != entry:
                raise ValueError("initializer did not come from chain.o")
        cases = direct(out, variant)
        # A separate diagnostic copy must stop at this precise symbol. This
        # detects dead substitutions even when the final report still matches.
        probe = bytearray(payload)
        struct.pack_into("<I", probe, entry - BASE, 0x08000000)
        run_board(emu, boot, probe, entry)
        log = run_board(emu, boot, payload, park)
        check_report(log, end)
        (out / (variant + ".log")).write_text(log)
        data[variant] = dict(
            direct_cases=cases,
            bytes=len(payload),
            sha256=hashlib.sha256(payload).hexdigest(),
            initializer=hex(entry),
            initializer_reached=True,
            worker_wake_tick=5,
            software_ticks=10,
            return_code=0,
        )
    return data


if __name__ == "__main__":
    directory = Path(sys.argv[1])
    result = json.dumps(verify(directory, Path(sys.argv[2])), indent=2)
    (directory / "verified.json").write_text(result + "\n")
    print(result)
