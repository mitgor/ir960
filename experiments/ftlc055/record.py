"""Audit four wall-time samples per distinct guest image and both route traces."""

import json
import platform
import sys
from pathlib import Path

from experiments.jt.doom.record import analyze, read, sha
from experiments.jt.icache.offset_report import cpu_samples
from modules import definition


def passes(port, baseline):
    return (
        port["frames"] == baseline["frames"]
        and port["median_host_fps"] >= baseline["median_host_fps"]
        and port["median_steps"] < 300000
    )


def record(d, w):
    old = read(Path("results/jt-sparse.json"))
    gcc = read(Path("results/jt-next.json"))
    oracle = read(Path("results/swift.json"))
    timed = w / "timed"
    same = sha(timed / "sparse.o") == sha(timed / "port.o")
    units = {
        "r_draw": ("R_DrawSpanLow", "R_DrawColumnLow"),
        "r_plane": ("R_DrawPlanes", "R_MapPlane"),
        "r_things": ("R_DrawMaskedColumn",),
        "r_segs": ("R_RenderSegLoop", "R_StoreWallRange"),
    }
    for unit, names in units.items():
        prev, now = [(path / (unit + ".ir")).read_text() for path in (d, w / "new")]
        for name in names:
            assert definition(prev, name) == definition(now, name), name
    assert sha(w / "gcc-doom/o3.o") == sha(timed / "o3.o")
    checks = {
        key: read(w / "verify" / (key + ".json"))
        for key in ("checked", "boundaries", "verify/cache")
    }
    for key in ("renderer", "extra"):
        checks[key] = read(w / "verify/verify" / (key + ".json"))["swift"]
    result = {
        "previous": "e745e4d9af9ade9df73c45c99ffbd3a4abbe8d4e",
        "ftlc": Path("ftlc.rev").read_text().strip(),
        "host": platform.machine(),
        "trials": 4,
        "flags": ["-O3", "-funroll-loops"],
        "shared_image": same,
        "checks": checks,
        "cache_model": oracle["cache_model"],
        "wad_sha256": oracle["wad_sha256"],
        "doom": {},
    }
    for n in ("640", "2000"):
        runs = {}
        for variant in ("port", "o3") if same else ("sparse", "port", "o3"):
            row = runs[variant] = analyze(timed, variant, int(n), oracle, 4)
            full = row["complete_3d"]
            row["host_samples"] = cpu_samples(timed, variant, n, full)
            if variant == "o3" or variant == "sparse" or same:
                ref = (gcc if variant == "o3" else old)["doom"][n]["runs"][
                    "o3" if variant == "o3" else "sparse"
                ]
                for key in ("image_sha256", "text_sha256", "window"):
                    assert row[key] == ref[key], (n, variant, key)
                for key in (
                    "frames",
                    "steps",
                    "median_steps",
                    "imiss",
                    "dmiss_rd",
                    "dmiss_wr",
                ):
                    assert full[key] == ref["complete_3d"][key], (n, variant, key)
            print(
                n,
                variant,
                full["median_steps"],
                full["median_host_fps"],
                full["imiss"] / full["frames"],
                (full["dmiss_rd"] + full["dmiss_wr"]) / full["frames"],
            )
        baseline = runs["port" if same else "sparse"]["complete_3d"]
        port = runs["port"]["complete_3d"]
        assert (
            port["frames"] == baseline["frames"] == runs["o3"]["complete_3d"]["frames"]
        )
        result["doom"][n] = {
            "runs": runs,
            "hashes_sha256": oracle["doom"][n]["hashes_sha256"],
            "passes": passes(port, baseline),
        }
    result["selected"] = (
        "port" if all(row["passes"] for row in result["doom"].values()) else "sparse"
    )
    rt = w / "rt"
    result["kernel"] = read(rt / "kernel.json")
    result["gzip"] = read(rt / "gzip.json")
    result["gzip_inputs"] = read(rt / "codec/results.json")["inputs"]
    for key in ("kernel", "gzip"):
        assert result[key]["prior"] == gcc[key]["next"]
    result["codec_asm_sha256"] = {
        "prior": sha(rt / "prior-codec.s"),
        "next": sha(rt / "codec/ir.s"),
    }
    return result


if __name__ == "__main__":
    data = record(*map(Path, sys.argv[1:]))
    (Path(sys.argv[2]) / "results.json").write_text(json.dumps(data, indent=2) + "\n")
