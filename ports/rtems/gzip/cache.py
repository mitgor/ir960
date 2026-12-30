"""Replay identical members in cold functional caches, checking board counts."""

from pathlib import Path
import hashlib
import json
import sys
from bench import Image
from ports.rtems.gzip.prepare import cases

HERE = Path(__file__).parent
# Match the low bits and spacing of the JT tuned board buffers for every build.
SRC = 0x200C10
PACK, DST, SCRATCH = SRC + 4096, SRC + 12292, SRC + 16392


def read(name):
    return json.loads((HERE / name).read_text())


def record(root):
    out = root / "cache"
    base = read("jt-tuned.json")
    inputs = cases((root / "gzip-fast/compiler.bin").read_bytes())
    variants = {k: base["runs"][k] for k in ("gcc", "hot", "o3", "o3u")}
    for label, filename in (
        ("general", "results"),
        ("jt", "jt"),
        ("tuned", "tuned"),
        ("jt_tuned", "jt-tuned"),
        ("cost", "cost"),
        ("packed", "packed"),
    ):
        row = read(filename + ".json")
        assert row["inputs"] == base["inputs"]
        variants[label] = row["runs"]["ir"]
    variants["experimental"] = read("study/results.json")["selects"]
    results = replay(root, out, variants, base, inputs)
    (out / "results.json").write_text(json.dumps(results, indent=2) + "\n")


def replay(root, out, variants, base, inputs):
    results = {}
    for variant, stats in variants.items():
        prefix = variant if variant in ("gcc", "hot", "o3", "o3u") else "ir"
        row = results[variant] = dict(code_bytes=stats["code_bytes"])
        for phase in ("encode", "decode"):
            metrics = row[phase] = dict.fromkeys(
                ("steps", "imiss", "dmiss_rd", "dmiss_wr"), 0
            )
            for name, data in inputs.items():
                member = (root / "gzip-fast" / (name + ".gz")).read_bytes()
                for kind, buf in (("sha256", data), ("gzip_sha256", member)):
                    assert hashlib.sha256(buf).hexdigest() == base["inputs"][name][kind]
                image = Image(variant, out)
                c = image.cpu
                c.cache = True
                c.r = [0] * 36
                c.r[1], c.r[31] = 0x300000, 0x300000 - 64
                if phase == "encode":
                    src, dst, raw, expected, ret = SRC, PACK, data, member, len(member)
                else:
                    src, dst, raw, expected, ret = PACK, DST, member, data, 1
                c.mem[src : src + len(raw)] = raw
                c.r[16:20] = [src, len(raw), dst, SCRATCH]
                c.run(image.sym[f"_{prefix}_gz_{phase}"], 2000000)
                assert (
                    c.r[16] == ret and c.mem[dst : dst + len(expected)] == expected
                ), (variant, phase, name)
                assert c.steps == stats["cases"][name][phase], (
                    variant,
                    phase,
                    name,
                    c.steps,
                )
                for k in metrics:
                    metrics[k] += getattr(c, k)
            assert metrics["steps"] == stats[phase]
        print(variant, row, flush=True)
    return results


if __name__ == "__main__":
    record(Path(sys.argv[1]))
