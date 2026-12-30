"""Generate pinned inputs and execute the same harness at the interpreter alias."""

import gzip
import json
import struct
import sys
from hashlib import sha256
from pathlib import Path

REPS = 12


def inputs(out, codec):
    expected = json.loads(Path("results/ftlc055.json").read_text())["gzip_inputs"]
    for obj, digest in {
        "ir.o": "411640eb367cd363081fdab2a138c953b6184e723f676671c7919e09d983a493",
        "o3u.o": "aaa7a2b9d0f902953b03253c1ce0739e86578b8a440d4b7b110edce38a2ace79",
    }.items():
        if sha256((out / obj).read_bytes()).hexdigest() != digest:
            raise ValueError(f"{obj} differs from tested build")
    rows = [(codec / (name + ".gz")).read_bytes() for name in expected]
    raw = [gzip.decompress(row) for row in rows]
    assert len(rows) == 4
    for meta, member, source in zip(expected.values(), rows, raw):
        assert len(source) == 4096 and sha256(source).hexdigest() == meta["sha256"]
        assert sha256(member).hexdigest() == meta["gzip_sha256"]
    with (out / "inputs.h").open("w") as f:
        print("#define REPS", REPS, file=f)
        print(
            "static U sizes[4]={" + ",".join(str(len(v)) for v in rows) + "};", file=f
        )
        for label, items, words in [("raw", raw, 1024), ("members", rows, 2048)]:
            print(f"static U {label}[4][{words}]={{", file=f)
            for item in items:
                vals = struct.iter_unpack("<I", item + bytes((-len(item)) % 4))
                print("{" + ",".join(hex(x) for (x,) in vals) + "},", file=f)
            print("};", file=f)


def verify(out):
    from manifest import describe

    from i960fast import CPU

    image = (out / "card.bin").read_bytes()
    sim = (out / "sim.bin").read_bytes()
    assert len(image) == len(sim) <= 0x20000
    for v, base in [("card", 0xC0710000), ("sim", 0x710000)]:
        symbols = {
            a[2]: int(a[0], 16)
            for a in map(str.split, (out / (v + ".sym")).read_text().splitlines())
            if len(a) == 3
        }
        assert symbols["_ram_payload_entry"] == base
        assert (
            symbols["_ir_base"] == base + 0x4000
            and symbols["_gcc_base"] == base + 0x8000
        )
    base = 0x710000
    c = CPU(0x900000, base, len(sim))
    c.mem[base : base + len(sim)] = sim
    c.r[16] = 0x805000
    c.r[1] = 0x601000
    c.r[31] = c.r[1] - 64
    for i in range(24, 30):
        c.r[i] = i
    saved = c.r[24:32]
    c.run(base, 400000000)
    assert c.r[16] == 0x96010555, hex(c.r[16])
    assert c.r[24:32] == saved and c.r[1] == 0x601000 and c.maxfp < 0x6F0000
    assert struct.unpack_from("<I", c.mem, 0x805000 + 160)[0] == 0x49520011
    meta = describe(image, 0)
    (out / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(meta["sha256"], len(image), c.steps, hex(c.maxfp))


if __name__ == "__main__":
    {"inputs": inputs, "verify": verify}[sys.argv[1]](*map(Path, sys.argv[2:]))
