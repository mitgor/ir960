"""Audit the linked controls, both complete chronological routes and all trials."""

import json
from pathlib import Path
import platform
import re
import subprocess
import sys
from experiments.jt.doom.record import analyze, read, sha


def check_entries(elf):
    # The control object is first in the map. All six replacement entry
    # points must lie beyond it, in the newly assembled renderer.
    text = Path(str(elf) + ".map").read_text()
    names = (
        "R_ScaleFromGlobalAngle",
        "R_PointToDist",
        "R_DrawVisSprite",
        "R_RenderMaskedSegRange",
        "R_FindPlane",
        "R_CheckPlane",
        "visplanes",
    )
    addresses = {}
    for name in names:
        [address] = re.findall(r"^\s*(0x[0-9a-f]+)\s+_" + name + r"$", text, re.M)
        addresses[name] = int(address, 16)
    assert addresses.pop("visplanes") % 8 == 0
    assert min(addresses.values()) >= 0x100000 + 0x5B170
    return addresses


def record(out):
    ref = read(Path("results/swift.json"))
    archive = Path("results/jt-sprint.json")
    previous = read(archive)
    checks = out / "verify"
    details = {
        name: read(checks / (name + ".json"))["swift"] for name in ("renderer", "extra")
    }
    details["private"] = read(checks / "cache.json")
    assert details["private"] == ref["cache_checks"]
    assert details["renderer"] == ref["renderer_checks"]["swift"]
    assert details["extra"] == ref["additional_checks"]["swift"]
    details["compact"] = read(out / "checked.json")
    assert details["compact"]["columns"] == 569
    assert min(details["compact"].values()) > 0
    info = {
        "previous": "3461f2c",
        "controls_sha256": sha(archive),
        "host": platform.machine(),
        "pypy": subprocess.check_output(
            ["pypy3", "--version"], stderr=subprocess.STDOUT, text=True
        ).strip(),
        "order": read(out / "order.json"),
        "direct": details,
        "new_entries": check_entries(out / "compact.640.1.json.elf"),
        "order_of_trials": [
            ["compact", "sprint", "portSwift", "o3"],
            ["o3", "portSwift", "sprint", "compact"],
        ],
        "doom": {},
    }
    for k in ("profiler_sha256", "wad_sha256", "cache_model", "warm"):
        info[k] = ref[k]
    for n in ("640", "2000"):
        old = previous["doom"][n]
        route = info["doom"][n] = {
            k: old[k] for k in ("keys_sha256", "hashes_sha256", "frames_matched")
        }
        runs = route["runs"] = {}
        matched = None
        for v in ("o3", "portSwift", "sprint", "compact"):
            r = runs[v] = analyze(out, v, int(n), ref, count=2)
            if v != "compact":
                saved = old["runs"][v]
                for k in ("median_steps", "steps", "imiss", "dmiss_rd", "dmiss_wr"):
                    assert r["complete_3d"][k] == saved["complete_3d"][k], (v, n, k)
                for k in ("image_sha256", "text_sha256", "window", "text_bytes"):
                    assert r[k] == saved[k], (v, n, k)
            view = r["complete_3d"]
            frames = [
                f
                for f in read(out / f"{v}.{n}.1.json")["per_frame"][8:]
                if f["render_steps"]
            ]
            ids = [f["frame"] for f in frames]
            if matched is None:
                matched = ids
            assert ids == matched and len(ids) == view["frames"]
            view["below_300k"] = sum(f["steps"] < 300000 for f in frames)
            view["middle_frames"] = [
                [f["frame"], f["steps"]]
                for f in sorted(frames, key=lambda x: x["steps"])[
                    (len(ids) - 1) // 2 : len(ids) // 2 + 1
                ]
            ]
            print(
                n,
                v,
                r["text_bytes"],
                view["median_steps"],
                view["below_300k"],
                round(view["median_host_fps"], 2),
                round(view["imiss"] / len(ids)),
                round((view["dmiss_rd"] + view["dmiss_wr"]) / len(ids)),
                [round(f, 2) for f in view["host_fps"]],
            )
        assert runs["compact"]["complete_3d"]["imiss"] < min(
            runs[v]["complete_3d"]["imiss"] for v in ("sprint", "portSwift")
        )
    (out / "results.json").write_text(json.dumps(info, indent=2) + "\n")


if __name__ == "__main__":
    record(Path(sys.argv[1]))
