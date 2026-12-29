"""Reconcile each timed process with the common frame oracle and prior build."""

import json
from pathlib import Path
import platform
import sys
import subprocess
from experiments.jt.doom.record import analyze, read, sha
from experiments.jt.compact.record import check_entries
from experiments.jt.icache.lower import layout

VARIANTS = ("tag", "local")


def verified(out, key, old):
    root = out / ("test-" + key)
    checks = root / "verify"
    details = {k: read(checks / (k + ".json"))["swift"] for k in ("renderer", "extra")}
    details["private"] = read(checks / "cache.json")
    details["next"] = read(root / "checked.json")
    previous = old["checks"]
    if "sparse" in previous:
        previous = {k: v for k, v in previous["sparse"].items() if k != "boundaries"}
    assert details == previous
    details["boundaries"] = read(root / "boundaries.json")
    expected = dict(floors=160, clips=128)
    if key in ("live", "sparse", "balance", "offset"):
        expected["sparse"] = 160
    if key == "balance":
        expected.update(vertical=160, silhouettes=225)
    assert details["boundaries"] == expected
    return details


def choose(doom, variants=VARIANTS, *, control="next", reduce_data=False):
    """Require each individual route to pass every gate before ranking."""

    def misses(view):
        return view["dmiss_rd"] + view["dmiss_wr"]

    if set(doom) != {"640", "2000"}:
        raise ValueError("Both routes required")
    for route in doom.values():
        runs = route["runs"]
        ref = runs[control]["complete_3d"]
        for key in variants:
            v = runs[key]["complete_3d"]
            runs[key]["pass"] = dict(
                fps=v["median_host_fps"] >= ref["median_host_fps"],
                instructions=v["median_steps"] < 300000,
                icache=v["imiss"] <= min(ref["imiss"], route["compact_imiss"]),
            )
            if reduce_data:
                runs[key]["pass"]["dcache"] = misses(v) < misses(ref)
    eligible = [
        k
        for k in variants
        if all(all(r["runs"][k]["pass"].values()) for r in doom.values())
    ]
    return min(
        eligible,
        key=lambda k: sum(r["runs"][k]["complete_3d"]["imiss"] for r in doom.values()),
        default=control,
    )


def record(out, variants, script, controls, *, control="next"):
    ref = read(Path("results/swift.json"))
    if control not in ("next", "sparse") or control not in controls:
        raise ValueError("invalid control")
    archive = Path(f"results/jt-{control}.json")
    old = read(archive)
    reference = Path("results/jt-compact.json")
    compact = read(reference)
    checks = {v: verified(out, v, old) for v in variants}
    result = dict(
        previous="dae49b0" if control == "next" else "76b015f",
        cache_reference="a0fb296",
        archive_sha256=sha(archive),
        cache_reference_sha256=sha(reference),
        host=platform.machine(),
        pypy=subprocess.check_output(
            ["pypy3", "--version"], stderr=subprocess.STDOUT, text=True
        ).strip(),
        checks=checks,
        entries={key: check_entries(out / f"{key}.640.1.json.elf") for key in variants},
        trials=[
            line.split()[4:]
            for line in Path(__file__).with_name(script).read_text().splitlines()
            if line.startswith("bash ")
        ],
        doom={},
    )
    for k in ("profiler_sha256", "wad_sha256", "cache_model", "warm"):
        result[k] = ref[k]
    for n in ("640", "2000"):
        prior = old["doom"][n]
        route = result["doom"][n] = {
            k: prior[k] for k in ("keys_sha256", "hashes_sha256", "frames_matched")
        }
        runs = route["runs"] = {}
        matched = None
        for key in (*controls, *variants):
            r = runs[key] = analyze(out, key, int(n), ref, count=len(result["trials"]))
            if key in controls:
                saved = prior["runs"][key]
                for k in ("image_sha256", "text_sha256", "window", "text_bytes"):
                    assert r[k] == saved[k], (key, n, k)
                for k in ("median_steps", "steps", "imiss", "dmiss_rd", "dmiss_wr"):
                    assert r["complete_3d"][k] == saved["complete_3d"][k], (key, n, k)
            view = r["complete_3d"]
            frames = [
                f
                for f in read(out / f"{key}.{n}.1.json")["per_frame"][8:]
                if f["render_steps"]
            ]
            ids = [f["frame"] for f in frames]
            if matched is None:
                matched = ids
            assert ids == matched and len(ids) == view["frames"]
            view["below_300k"] = sum(f["steps"] < 300000 for f in frames)
            view["p90_steps"] = sorted(f["steps"] for f in frames)[
                (9 * len(ids) - 1) // 10
            ]
            print(
                n,
                key,
                view["median_steps"],
                view["below_300k"],
                round(view["median_host_fps"], 2),
                [round(x, 2) for x in view["host_fps"]],
                round(view["imiss"] / len(ids)),
                round((view["dmiss_rd"] + view["dmiss_wr"]) / len(ids)),
            )
            if key in variants:
                r["wall_base"] = layout(out / f"{key}.{n}.1.json.elf.map")
        baseline = compact["doom"][n]
        for field in ("keys_sha256", "hashes_sha256", "frames_matched"):
            assert baseline[field] == route[field]
        ceiling = baseline["runs"]["compact"]["complete_3d"]
        assert ceiling["frames"] == len(matched)
        route["compact_imiss"] = ceiling["imiss"]
    result["selected"] = choose(
        result["doom"], variants, control=control, reduce_data=control == "sparse"
    )
    return result


def compare(first, paired):
    initial = record(first, VARIANTS, "time.sh", ("o3", "next"))
    final = record(paired, ("fall",), "paired.sh", ("next",))
    # Keep both studies separate. Each uses its own previous-IR960 timings.
    final["initial"] = initial
    (paired / "results.json").write_text(json.dumps(final, indent=2) + "\n")
    print("Selected", final["selected"])
    if final["selected"] == "next":
        print("Fall-through build failed at least one route. Retain dae49b0.")


if __name__ == "__main__":
    compare(*map(Path, sys.argv[1:]))
