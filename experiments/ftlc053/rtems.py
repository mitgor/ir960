"""Measure bounded startup and explicit guest memory accesses in a private sim5 build."""

from pathlib import Path
import json
import shutil
import subprocess
import sys
from ports.rtems.ten.record import measure
from ports.rtems.ten.direct import direct


def instrument(src, dest):
    dest.mkdir()
    for name in ("board_memory.h", "build.sh"):
        shutil.copy(src / name, dest)
    shutil.copytree(src / "third_party", dest / "third_party")
    dispatch = "\n        core.cycle();"
    runner = (src / "runner.cc").read_text()
    assert runner.count(dispatch) == 1
    marker = """
        traceKernel = ip >= 0xc0710000 && ip < 0xc078f000;
        if (traceKernel) std::printf("ip %08x\\n", unsigned(ip));"""
    (dest / "runner.cc").write_text(
        "bool traceKernel = false;\n" + runner.replace(dispatch, marker + dispatch)
    )
    interp = dest / "third_party/sim5/src/Interpreter.cc"
    text = interp.read_text()
    # Observe the effective address once. LDA and branch targets are not data.
    for op in ("ld", "st"):
        for suffix, width in zip(
            ("ob", "ib", "os", "is", "", "l", "t", "q"), (1, 1, 2, 2, 4, 8, 12, 16)
        ):
            key = "case Opcodes::" + op + suffix + ":"
            assert text.count(key) == 1
            start = text.index(key)
            end = text.index("break;", start)
            stmt = text[start:end]
            assert stmt.count("computeAddress()") == 1
            text = (
                text[:start]
                + stmt.replace(
                    "computeAddress()",
                    f"traceData(computeAddress(), '{op[0]}', {width})",
                )
                + text[end:]
            )
    interp.write_text(
        """#include <cstdio>
extern bool traceKernel;
static unsigned traceData(unsigned addr, char op, unsigned width) {
    if (traceKernel) std::printf("mem %c %08x %u\\n", op, addr, width);
    return addr;
}
"""
        + text
    )
    subprocess.run(["sh", dest / "build.sh"], check=True)
    return dest / "build/accele160-emu"


def cache(log):
    # Cold on kernel entry. Each instruction start touches one line.
    ic = [[] for _ in range(512)]
    dc = [None] * 256
    misses = dict(imiss=0, dmiss_rd=0, dmiss_wr=0)
    for line in log.splitlines():
        if line.startswith("ip "):
            tag = int(line.split()[1], 16) >> 4
            ways = ic[tag % 512]
            if tag in ways:
                ways.remove(tag)
            else:
                misses["imiss"] += 1
            ways.insert(0, tag)
            del ways[2:]
        elif line.startswith("mem "):
            _, op, addr, size = line.split()
            addr = int(addr, 16)
            for word in range(addr // 4, (addr + int(size) + 3) // 4):
                tag = word // 4
                i = tag % 256
                if op == "s":
                    misses["dmiss_wr"] += dc[i] is None or dc[i][0] != tag
                else:
                    if dc[i] is None or dc[i][0] != tag:
                        dc[i] = (tag, set())
                    valid = dc[i][1]
                    misses["dmiss_rd"] += word not in valid
                    valid.add(word)
    return misses


def record(root, out, src):
    emu = instrument(src, out / "emu")
    for f in ("boot.bin", "boot.sym"):
        shutil.copy(root / f, out)
    result = {"checks": direct(root / "ten", out / "nine")}
    for v in ("all_o2", "all_unrolled"):
        rows = result[v] = {}
        for label, folder in (("gcc", "ten"), ("prior", "nine"), ("port", "nine")):
            p = out / label
            p.mkdir(exist_ok=True)
            base = (out if label == "port" else root) / folder
            for ext in (".bin", ".map", ".sym"):
                shutil.copy(base / (v + ext), p)
            row = measure(p, v, emu)
            old = json.loads(
                (Path("ports/rtems") / folder / "results.json").read_text()
            )[v]
            assert all(old[k] == val for k, val in row.items())
            counts = cache((p / (v + ".trace")).read_text())
            assert min(counts.values()) > 0
            rows[label] = {**row, **counts}
            print(v, label, row["kernel_instructions"], row["text_bytes"], counts)
        assert rows["prior"] == rows["port"]
    (out / "rtems.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    record(*(Path(p).resolve() for p in sys.argv[1:]))
