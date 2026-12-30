"""One bounded RAM1 run under the existing exclusive Accele160 transport."""

import argparse
import fcntl
import itertools
import json
import mmap
import os
import statistics
import struct
import sys
import time
from pathlib import Path


def batch_times(samples):
    """Exclude the preflight interval from marker 0 to marker 1."""
    if [v[0] for v in samples] != list(range(18)):
        raise ValueError("incomplete phase record")
    order = ["ir", "gcc", "gcc", "ir", "gcc", "ir", "ir", "gcc"]
    times = {
        name: [] for name in ("ir_encode", "ir_decode", "gcc_encode", "gcc_decode")
    }
    for i, (before, after) in enumerate(itertools.pairwise(samples[1:])):
        key = order[i // 2] + ("_decode" if i % 2 else "_encode")
        times[key].append((after[1] - before[1]) / 1e6)
    return times


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--boot", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.project / "host/accele160/flash"))
    from run_ram_payload import (
        DEVICE,
        PEER,
        TARGET,
        Ram1,
        describe,
        require_unbound_or_absent,
        select,
    )

    image = Path("card.bin").read_bytes()
    meta = json.loads(Path("manifest.json").read_text())
    if (
        describe(image, 0) != meta
        or meta["sha256"] != args.sha256
        or len(image) > 0x20000
    ):
        raise ValueError("unexpected RAM1 payload")
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    if boot != args.boot or Path("receipt.json").exists():
        raise ValueError("boot or receipt mismatch")
    with open("/run/lock/i960-loadrun.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        card = select(TARGET, "accele160")
        peer = require_unbound_or_absent(PEER, "accele160")
        if (
            card["driver"] is not None
            or peer["present"]
            or list(DEVICE.glob("host*/target*/*/block/*"))
        ):
            raise RuntimeError("single unbound card required")
        with (DEVICE / "config").open("rb") as cfg:
            if os.pread(cfg.fileno(), 4, 0x44) != bytes.fromhex("000000c0"):
                raise RuntimeError("unexpected PIATVR")
        with (
            (DEVICE / "resource0").open("rb") as bar,
            mmap.mmap(bar.fileno(), 8192, access=mmap.ACCESS_READ) as status,
        ):
            pci = struct.unpack_from("<8I", status, 0x1EE0)
            rtems = struct.unpack_from("<16I", status, 0x1F00)
            if (
                pci[0] != 0x30494350
                or pci[4:6] != (0x00501069, 0x00541069)
                or rtems[:2] != (0x32544753, 0x2000)
                or rtems[7] != 0x50415353
            ):
                raise RuntimeError("native RTEMS identity or PASS absent")
        result = {
            "boot": boot,
            "card": card,
            "sha256": args.sha256,
            "flash_writes": 0,
            "repetitions": 12,
            "pci0": [hex(v) for v in pci],
            "rtems": [hex(v) for v in rtems],
        }
        samples = []
        with Ram1() as link:
            if link.sequence != 0:
                raise RuntimeError("need a fresh RAM1 session")
            if not args.live:
                print("Verified boot, card, RTEMS, RAM1, image and manifest")
                return
            link.upload(image, meta, run=False)
            result["run_sequence"] = link.start_run()
            print("RAM1 sealed, RUN", result["run_sequence"], flush=True)
            deadline = time.monotonic() + 120
            last = time.monotonic_ns()
            prev = -1
            while time.monotonic() < deadline:
                mark = link.word(40)
                now = time.monotonic_ns()
                if 0x49520000 <= mark <= 0x49520011 and mark != prev:
                    samples.append((mark - 0x49520000, now, now - last))
                    prev = mark
                    print(samples[-1], flush=True)
                last = now
                if link.word(2) == link.pending_run:
                    result["return_word"] = hex(link.poll_run_return())
                    break
                time.sleep(0.00025)
            else:
                result["error"] = "RUN timeout"
            if prev == 0x49520010 and link.word(40) == 0x49520011:
                now = time.monotonic_ns()
                samples.append((17, now, now - last))
        result["samples"] = samples
        valid = result.get("return_word") == "0x96010555" and [
            v[0] for v in samples
        ] == list(range(18))
        result["passed"] = valid
        if valid:
            times = batch_times(samples)
            result["batch_ms"] = times
            result["median_batch_ms"] = {
                k: statistics.median(v) for k, v in times.items()
            }
        Path("receipt.json").write_text(json.dumps(result, indent=2) + "\n")
        print(result.get("return_word"), result.get("median_batch_ms"), flush=True)
        if not valid:
            raise RuntimeError("RAM1 result or phase sequence mismatch")


if __name__ == "__main__":
    main()
