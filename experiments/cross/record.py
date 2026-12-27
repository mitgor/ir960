"""Charge inlined work to disjoint caller/callee groups for all three builds."""

import json
import os
import platform
import subprocess
import sys
from pathlib import Path

from experiments.cross.lower import calls, generate, sources
from experiments.six.record import sample, sha

groups = {
    "copy": ["doom_nl_memcpy"],
    "columns": ["R_DrawColumnLow", "doom_column_c"],
    "multiply": ["FixedMul", *calls],
    "spans": ["R_DrawSpanLow", "doom_span"],
    "automap": ["AM_drawWalls"],
    "patches": ["V_DrawPatch"],
}
variants = {
    "gcc30": "Optimized GCC for all 30 substitutions",
    "prior": "IR960 with the previous six passes",
    "cross": "IR960 with the cross-function passes",
}
names = [item for group in groups.values() for item in group]
inlined = {"doom_column_c", "doom_span"}
assert len(names) == len(set(names)) and set(names) == set(sources)


def workload(out, n, key, reference):
    old = reference["doom"][str(n)]
    assert sha(key) == old["keys_sha256"]
    rows = {}
    other = {}
    for v in variants:
        optional = {"AM_drawWalls", "AM_clipMline"} if n == 168 else set()
        if v == "cross":
            optional.update(inlined)
        row, other[v] = sample(
            out, v, n, reference, names=names, optional=optional, repetitions=6
        )
        if v != "cross":
            baseline = old["runs"]["candidate" if v == "prior" else "gcc30"]
            for field in ("image_sha256", "text_sha256", "window"):
                assert row[field] == baseline[field], (v, n, field)
        row["groups"] = {
            k: sum(row["functions"][name]["instructions"] for name in members)
            for k, members in groups.items()
        }
        total = row.pop("six_instructions")
        assert sum(row["groups"].values()) == total
        rows[v] = row
    for name in names:
        entries = {v: r["functions"][name]["entries"] for v, r in rows.items()}
        assert entries["gcc30"] == entries["prior"], (n, name, entries)
        if name in inlined:
            assert entries["cross"] == 0, (n, name, entries)
        elif name == "FixedMul":
            assert 0 < entries["cross"] < entries["prior"], (n, name, entries)
        else:
            assert entries["prior"] == entries["cross"], (n, name, entries)
    # The span wrapper used a tail jump. Only column and multiply calls
    # should disappear from the interpreter's actual call counter.
    removed = sum(
        rows["prior"]["functions"][name]["entries"]
        - rows["cross"]["functions"][name]["entries"]
        for name in ("doom_column_c", "FixedMul")
    )
    assert (
        rows["prior"]["window"]["calls"] - rows["cross"]["window"]["calls"] == removed
    ), n
    assert other["cross"] == other["prior"], n
    savings = {
        k: rows["prior"]["groups"][k] - rows["cross"]["groups"][k] for k in groups
    }
    assert (
        sum(savings.values())
        == rows["prior"]["window"]["steps"] - rows["cross"]["window"]["steps"]
    )
    return dict(
        frames_matched=n,
        keys_sha256=sha(key),
        hashes_sha256=old["hashes_sha256"],
        savings_vs_prior=savings,
        runs=rows,
    )


def record(out):
    root = Path(os.environ["I960_ROOT"])
    tools = root / "docs/research/i960-doom-offline-profiler/tools"
    prior = Path("results/six.json")
    reference = json.loads(prior.read_text())
    for name, digest in reference["profiler_sha256"].items():
        assert sha(tools / name) == digest
    assert json.loads((out.parent / "inputs.json").read_text()) == reference["inputs"]
    keys = {
        168: tools / "keys.txt",
        512: Path("experiments/tune/route.txt"),
        640: Path("experiments/three/route.txt"),
        2000: tools / "keys3.txt",
    }
    src = set(reference["source_sha256"])
    src.update(str(p) for p in Path("experiments/cross").iterdir() if p.is_file())
    # Regenerate from the pinned input and check the link order, including
    # every untouched object. Inlining leaves the standalone entry points.
    changed = generate(out.parent)
    for name, assembly in changed.items():
        assert (out / (name + ".cross.s")).read_text() == assembly, name

    def objects(path):
        return [
            line.split()[1]
            for line in path.read_text().splitlines()
            if line.startswith("LOAD ")
        ]

    expected = []
    for path in objects(out.parent / "six/candidate.map"):
        name = Path(path).name.split(".")[0]
        expected.append(f"../cross/{name}.cross.o" if name in changed else path)
    assert objects(out / "cross.map") == expected
    for name in changed:
        assert expected.count(f"../cross/{name}.cross.o") == 1, name
    report = {
        k: reference[k]
        for k in ("ftlc", "gcc", "profiler_sha256", "wad_sha256", "warm", "inputs")
    }
    report.update(
        prior_sha256=sha(prior),
        i960=subprocess.check_output(
            ["git", "-C", root, "rev-parse", "HEAD"], text=True
        ).strip(),
        host=platform.platform(),
        pypy=subprocess.check_output(["pypy3", "--version"], text=True).strip(),
        source_sha256={s: sha(Path(s)) for s in sorted(src)},
        assembly_sha256={name: sha(out / (name + ".cross.s")) for name in changed},
        groups=groups,
        variants=variants,
        direct=json.loads((out / "direct.json").read_text()),
        renderer=json.loads((out / "renderer.json").read_text()),
        doom={str(n): workload(out, n, key, reference) for n, key in keys.items()},
    )
    (out / "cross.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    record(Path(sys.argv[1]))
