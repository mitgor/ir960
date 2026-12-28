"""Measure instructions inside each codec and verify every gzip member."""

from pathlib import Path
import hashlib
import json
import re
import struct
import subprocess
import sys
import tempfile
import zlib

from ports.rtems.check import check_report, run_board, symbol
from ports.rtems.ten.trace import build
from ports.rtems.gzip.prepare import cases, HERE


def instrument(mark):
    return f"""
        static unsigned lo=0,hi=0,count=0,first=0,runs=0;
        static bool inside=false;
        if (ip == {mark}u) {{
            unsigned phase = core.readGPR(16);
            lo=core.readGPR(17);
            hi=core.readGPR(18);
            unsigned buf=core.readGPR(19), bytes=core.readGPR(20);
            std::printf("codec %u %08x %08x %08x %u %u %u ",phase,lo,hi,first,runs,count,bytes);
            for (unsigned j=0;j<bytes && j<8192;j+=4)
                std::printf("%08x",unsigned(core.read32(buf+j)));
            std::puts("");
            count=first=runs=0;
            if (phase==3) lo=hi=0;
        }}
        if (ip>=lo && ip<hi) {{
            if (!inside) {{first=ip; ++runs;}}
            ++count;
            inside=true;
        }} else inside=false;"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def validate_member(member, data):
    if subprocess.check_output(["gzip", "-dc"], input=member) != data:
        raise ValueError("system gzip mismatch")
    decoder = zlib.decompressobj(31)
    if decoder.decompress(member) != data or not decoder.eof or decoder.unused_data:
        raise ValueError("unexpected gzip member")


def records(log):
    for line in log.splitlines():
        if not line.startswith("codec "):
            continue
        _, phase, lo, hi, entry, runs, steps, n, words = line.split()
        raw = b"".join(
            struct.pack("<I", int(words[i : i + 8], 16))
            for i in range(0, len(words), 8)
        )
        if not 0 < int(n) <= len(raw) <= 8192:
            raise ValueError("invalid output size")
        yield (
            int(phase),
            int(lo, 16),
            int(hi, 16),
            int(entry, 16),
            int(runs),
            int(steps),
            raw[: int(n)],
        )


def check_controls(report, baseline):
    for k in ("codec_sha256", "inputs"):
        if report[k] != baseline[k]:
            raise ValueError(f"{k} differs from previous gzip benchmark")
    for v in ("gcc", "hot", "o3", "o3u"):
        if report["runs"][v] != baseline["runs"][v]:
            raise ValueError(f"GCC control changed: {v}")


def record(out, src, tuned=False):
    sym = out / "bench.sym"
    end = symbol(sym, "__bss_end")
    boot = (out.parent / "boot.bin").read_bytes()
    stop = symbol(out.parent / "boot.sym", "park")
    image = (out / "bench.bin").read_bytes()

    def run(emu):
        return run_board(emu, boot, image, stop, max_steps=100000000)

    log = run(src / "build/accele160-emu")
    [tail] = re.findall(r"^checkpoint native-report (.+)$", log, re.M)
    emitted = int(tail.split()[-4], 16)
    expected = [emitted, 5, 3, 0x475A4950]
    check_report(log, end, expected)
    if not 0 < emitted <= 12000:
        raise ValueError("bad native size")
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        dest = Path(tmp) / "emu"
        build(src, dest, instrument(symbol(sym, "_gzip_mark")))
        trace = run(dest / "build/accele160-emu")
    check_report(trace, end, expected)
    rows = records(trace)
    inputs = cases((out / "compiler.bin").read_bytes())
    report = dict(
        codec_sha256=sha((HERE / "codec.c").read_bytes()),
        image_sha256=sha(image),
        inputs={},
        runs={},
    )
    streams = {}
    for v in ("gcc", "hot", "o3", "o3u", "ir", "resident"):
        if v == "resident":
            lo = symbol(sym, "_arena") + 24000 * 4
            hi = lo + emitted * 4
        else:
            lo, hi = (symbol(sym, "_" + v + "_" + k) for k in ("lo", "hi"))
        stats = report["runs"][v] = dict(
            code_bytes=hi - lo, encode=0, decode=0, cases={}
        )
        for name, data in inputs.items():
            case = stats["cases"][name] = {}
            for p, func in enumerate(("input", "encode", "decode"), 1):
                phase, a, b, entry, runs, steps, raw = next(rows)
                if (
                    (phase, a, b) != (p, lo, hi)
                    or runs != int(p != 1)
                    or (steps > 0) != (p != 1)
                ):
                    raise ValueError((v, name, func, phase, a, b, entry, runs, steps))
                if p != 1:
                    if v != "resident" and entry != symbol(
                        sym, "_" + v + "_gz_" + func
                    ):
                        raise ValueError("wrong codec entry")
                    stats[func] += steps
                    case[func] = steps
                if phase == 2:
                    validate_member(raw, data)
                    if streams.setdefault(name, raw) != raw:
                        raise ValueError("gzip output differs")
                elif raw != data:
                    raise ValueError("uncompressed data mismatch")
        print(v, stats, flush=True)
    if next(rows, None) is not None:
        raise ValueError("extra benchmark records")
    for name, data in inputs.items():
        raw = streams[name]
        report["inputs"][name] = dict(
            bytes=len(data), sha256=sha(data), gzip_bytes=len(raw), gzip_sha256=sha(raw)
        )
        (out / (name + ".gz")).write_bytes(raw)
    if tuned:
        check_controls(report, json.loads((HERE / "results.json").read_text()))
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    record(
        Path(sys.argv[1]).resolve(),
        Path(sys.argv[2]).resolve(),
        "--tuned" in sys.argv or "--jt" in sys.argv,
    )
