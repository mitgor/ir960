"""Prepare the same inputs and RTEMS harness for every compiler."""

import hashlib
import json
from pathlib import Path
import sys
import struct
from ports.rtems.selfhost.build import worker_app

HERE = Path(__file__).parent


def cases(compiler):
    x = 960
    noise = bytearray()
    for _ in range(4096):
        x = (1664525 * x + 1013904223) & 0xFFFFFFFF
        noise.append(x >> 24)
    return dict(
        repeat=b"IR960 RTEMS gzip" * 256,
        source=(HERE.parent / "selfhost/compiler.c").read_bytes()[:4096],
        binary=compiler[:4096],
        noise=bytes(noise),
    )


def prepare(out, root, tuned=False):
    base = out.parent / "selfhost"
    compiler = (base / "compiler.bin").read_bytes()
    receipt = json.loads((HERE.parent / "selfhost/resident.json").read_text())
    if hashlib.sha256(compiler).hexdigest() != receipt["generation_sha256"][0]:
        raise ValueError("resident compiler changed")
    (out / "compiler.bin").write_bytes(compiler)
    seed = compiler
    if tuned:
        seed = (out.parent / "registers/compiler.bin").read_bytes()
        receipt = json.loads(
            (HERE.parent / "selfhost/registers/resident.json").read_text()
        )
        if hashlib.sha256(seed).hexdigest() != receipt["generation_sha256"][0]:
            raise ValueError("register compiler changed")
    (out / "seed.bin").write_bytes(seed)
    (out / "resident.s").write_text(
        f'.text\n.align 4\n.globl _ir960_compile_c\n.Lcode:\n.incbin "seed.bin"\n.set _ir960_compile_c,.Lcode+{receipt["entry_offset"]}\n'
    )
    (out / "app.c").write_text(worker_app(root / "app.c", "gzip_benchmark"))
    codec = (HERE / "codec.c").read_text()
    if not codec.isascii() or len(codec) > 21948:
        raise ValueError("codec exceeds compiler arena")
    rows = []
    for data in cases(compiler).values():
        rows.append("{" + ",".join(hex(x) for x in struct.unpack("<1024I", data)) + "}")
    (out / "data.h").write_text(
        "static const char codec[]="
        + json.dumps(codec)
        + ";\nstatic const unsigned cases[4][1024]={\n"
        + ",\n".join(rows)
        + "};\n"
    )
    text = (root / "link.ld").read_text()
    if text.count("*(.text*)") != 1:
        raise ValueError("check platform script")
    regions = "".join(
        f". = ALIGN(16); _{v}_lo = .; {v}.o(.text*) _{v}_hi = .;\n"
        for v in ("gcc", "hot", "o3", "o3u", "ir")
    )
    (out / "bench.ld").write_text(text.replace("*(.text*)", regions + "*(.text*)"))


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]), "--tuned" in sys.argv)
