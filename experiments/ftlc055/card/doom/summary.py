"""Reconcile complete-frame intervals and pixel hashes with the original trace."""

import hashlib
import json
import sys
from pathlib import Path


def summarize(artifact, receipt, oracle):
    reference = json.loads(artifact.read_text())
    row = json.loads(receipt.read_text())
    n = row["frames"]
    frames = reference["per_frame"]
    if (
        len(frames) != n
        or [f["frame"] for f in frames] != list(range(1, n + 1))
        or row["checked_frames"] != n
        or row["flash_writes"] != 0
        or row["checksum_interval"] != 1
        or row["return_word"] != "0x9601b001"
        or row["engine_return"] != "0x454e4702"
    ):
        raise ValueError("incomplete or invalid RAM1 result")
    digest = hashlib.sha256("".join(f["hash"] for f in frames).encode()).hexdigest()
    if (
        row["wad_sha256"] != oracle["wad_sha256"]
        or row["hashes_sha256"] != oracle["doom"][str(n)]["hashes_sha256"]
        or row["hashes_sha256"] != digest
    ):
        raise ValueError("replay does not match the reference")
    if len(row["frame_ns"]) != n - 1 or min(row["frame_ns"]) <= 0:
        raise ValueError("invalid delivery intervals")
    selected = [f["frame"] for f in frames[8:] if f["render_steps"]]
    if not selected:
        raise ValueError("no complete 3D frames")
    intervals = [row["frame_ns"][f - 2] for f in selected]
    return {
        "selected": len(selected),
        "fps_3d": len(selected) * 1e9 / sum(intervals),
        "fps_window": (n - 8) * 1e9 / sum(row["frame_ns"][7:]),
        "boot": row["boot_id"],
    }


if __name__ == "__main__":
    timed = Path(sys.argv[1])
    oracle = json.loads(Path("results/ftlc055.json").read_text())
    for path in sorted(Path("results/card055").glob("doom-*-[0-9]*.json")):
        _, key, n = path.stem.split("-")
        print(key, n, summarize(timed / f"{key}.{n}.1.json", path, oracle))
