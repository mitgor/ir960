"""Extract and compare the RAM compilers and require execution in each stage."""

import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import tempfile

from ports.rtems.check import check_report, run_board, symbol
from ports.rtems.ten.trace import build


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify(out, src, variant):
    sym = out / (variant + ".sym")
    payload = (out / (variant + ".bin")).read_bytes()
    boot = (out.parent / "boot.bin").read_bytes()
    stop = symbol(out.parent / "boot.sym", "park")
    end = symbol(sym, "__bss_end")
    start = symbol(sym, "_generations")
    sample = symbol(sym, "_sample")
    seed = symbol(sym, "_ir960_compile_c")

    def run(emu):
        return run_board(emu, boot, payload, stop, max_steps=50000000)

    log = run(src / "build/accele160-emu")
    [tail] = re.findall(r"^checkpoint native-report (.+)$", log, re.M)
    words, program = (int(x, 16) for x in tail.split()[-3:-1])
    expected = [3, words, program, 0x960C0003]
    check_report(log, end, expected)
    if not (0 < words <= 12000 and 0 < program <= 1024):
        raise ValueError("unexpected image lengths")
    # Observe transitions into the compiler banks and dump their contents
    # once, at kernel return. No image changes or simulated host services.
    probe = f"""
        static unsigned prev=0;
        unsigned region=0;
        if (ip == {seed}u) std::puts("seed");
        if (ip >= {start}u && ip < {start + 144000}u)
            region=1+(ip-{start}u)/48000;
        if (ip >= {sample}u && ip < {sample + 4096}u) region=4;
        if (region && region!=prev) std::printf("enter %u %08x\\n",region,unsigned(ip));
        prev=region;
        if (ip == 0xc071006cu) {{
            for (unsigned bank=0;bank<4;bank++) {{
                unsigned base=bank==3 ? {sample}u : {start}u+bank*48000;
                unsigned n=bank==3 ? {program}u : {words}u;
                std::printf("words ");
                for (unsigned j=0;j<n;j++)
                    std::printf("%08x",unsigned(core.read32(base+4*j)));
                std::puts("");
            }}
        }}"""
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        dest = Path(tmp) / "emu"
        build(src, dest, probe)
        trace = run(dest / "build/accele160-emu")
    check_report(trace, end, expected)
    calls = [
        (int(n), int(a, 16))
        for n, a in re.findall(r"^enter (\d) ([0-9a-f]{8})$", trace, re.M)
    ]
    if (
        trace.splitlines().count("seed") != 1
        or [n for n, _ in calls] != [1, 2, 3] + [4] * 290
    ):
        raise ValueError(f"unexpected generated calls: {calls[:6]}, total {len(calls)}")
    offsets = {address - start - 48000 * (bank - 1) for bank, address in calls[:3]}
    [entry] = offsets
    if not (0 <= entry < words * 4 and entry % 4 == 0):
        raise ValueError("invalid compiler entry")
    program_entries = [a - sample for _, a in calls[3:]]
    if len(set(program_entries)) != 3 or max(program_entries) >= 4 * program:
        raise ValueError("missing program entry")
    images = [
        b"".join(struct.pack("<I", int(w, 16)) for w in re.findall(".{8}", line))
        for line in re.findall("^words ([0-9a-f]+)$", trace, re.M)
    ]
    a, b, c, test = images
    if not (len(a) == words * 4 and a == b == c and len(test) == program * 4):
        raise ValueError("RAM image mismatch")
    if variant == "bootstrap":
        (out / "compiler.bin").write_bytes(a)
        (out / "resident.s").write_text(
            f'.text\n.align 4\n.globl _ir960_compile_c\n.Lcode:\n.incbin "compiler.bin"\n.set _ir960_compile_c,.Lcode+{entry}\n'
        )
    else:
        if (
            a != (out / "compiler.bin").read_bytes()
            or payload[seed - entry - 0xC0710000 : seed - entry - 0xC0710000 + len(a)]
            != a
        ):
            raise ValueError("resident compiler changed")
    result = dict(
        payload_bytes=len(payload),
        payload_sha256=sha(payload),
        source_sha256=sha((out / "seed.c").read_bytes()),
        compiler_bytes=len(a),
        entry_offset=entry,
        generation_sha256=[sha(x) for x in (a, b, c)],
        program_bytes=len(test),
        program_sha256=sha(test),
        program_calls=len(program_entries),
    )
    print(variant, result)
    (out / (variant + ".json")).write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    verify(Path(sys.argv[1]), Path(sys.argv[2]).resolve(), sys.argv[3])
