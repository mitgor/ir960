"""Reconcile card delivery intervals with the pinned FTLC 0.5.5 Doom routes."""

import argparse
import hashlib
import json
from pathlib import Path

# Inclusive, one-based frame numbers. Pass the timed directory to re-derive
# these from both engine traces and verify their complete pixel sequences.
RANGES = {
    640: [(9, 104), (214, 377), (488, 640)],
    2000: [
        (9, 82),
        (180, 313),
        (357, 361),
        (885, 886),
        (1109, 1175),
        (1395, 1561),
        (1623, 1794),
        (1802, 1844),
        (1915, 2000),
    ],
}


def summarize(artifact, receipt, oracle):
    row = json.loads(receipt.read_text())
    n = row["frames"]
    if (
        row["checked_frames"] != n
        or row["flash_writes"] != 0
        or row["checksum_interval"] != 1
        or row["return_word"] != "0x9601b001"
        or row["engine_return"] != "0x454e4702"
    ):
        raise ValueError("incomplete or invalid RAM1 result")
    if (
        row["wad_sha256"] != oracle["wad_sha256"]
        or row["hashes_sha256"] != oracle["doom"][str(n)]["hashes_sha256"]
    ):
        raise ValueError("replay does not match the reference")
    if len(row["frame_ns"]) != n - 1 or min(row["frame_ns"]) <= 0:
        raise ValueError("invalid delivery intervals")
    selected = [f for lo, hi in RANGES.get(n, []) for f in range(lo, hi + 1)]
    if artifact is not None:
        frames = json.loads(artifact.read_text())["per_frame"]
        digest = hashlib.sha256("".join(f["hash"] for f in frames).encode()).hexdigest()
        if [f["frame"] for f in frames] != list(range(1, n + 1)) or row[
            "hashes_sha256"
        ] != digest:
            raise ValueError("inconsistent timing trace")
        traced = [f["frame"] for f in frames[8:] if f["render_steps"]]
        if selected and selected != traced:
            raise ValueError("complete 3D frame selection changed")
        selected = traced
    if not selected:
        raise ValueError("no complete 3D frames")
    # Index zero is the interval from frame 1 to frame 2.
    intervals = [row["frame_ns"][f - 2] for f in selected]
    return {
        "selected": len(selected),
        "fps_3d": len(selected) * 1e9 / sum(intervals),
        "fps_window": (n - 8) * 1e9 / sum(row["frame_ns"][7:]),
        "boot": row["boot_id"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timed", nargs="?", type=Path)
    timed = parser.parse_args().timed
    oracle = json.loads(Path("results/ftlc055.json").read_text())
    for path in sorted(Path("results/card055").glob("doom-*-[0-9]*.json")):
        _, key, n = path.stem.split("-")
        trace = timed / f"{key}.{n}.1.json" if timed else None
        print(key, n, summarize(trace, path, oracle))
