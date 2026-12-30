"""Generate an isolated harness from the native Doom runner in the i960 checkout."""

import json
import os
import shutil
import sys
from hashlib import sha256
from pathlib import Path

out = Path(sys.argv[1])
root = Path(os.environ["I960_ROOT"])
ref = json.loads(Path("results/ftlc055.json").read_text())
wad = Path(os.environ["I960_WORK"]) / "wad-pinned/freedoom1.wad"
assert sha256(wad.read_bytes()).hexdigest() == ref["wad_sha256"]
for n in ("640", "2000"):
    for v in ("port", "o3"):
        replay = json.loads((out / f"{v}-{n}.json").read_text())
        frames = replay["per_frame"]
        assert replay["guest_heap"] < 0x660000 and len(frames) == int(n)
        assert replay["wad_sha256"] == ref["wad_sha256"]
        assert (
            sha256("".join(f["hash"] for f in frames).encode()).hexdigest()
            == ref["doom"][n]["hashes_sha256"]
        )
        timed = Path(sys.argv[2])
        assert (
            sha256((out / (v + ".o")).read_bytes()).hexdigest()
            == ref["doom"][n]["runs"][v]["image_sha256"]
        )
        original = json.loads((timed / f"{v}.{n}.1.json").read_text())["per_frame"]
        assert [f["hash"] for f in original] == [f["hash"] for f in frames]
        selected = [f["frame"] for f in original[8:] if f["render_steps"]]
        (out / f"route-{n}.json").write_text(
            json.dumps({"hashes": [f["hash"] for f in frames], "selected": selected})
        )
for glob in [
    "rtems/accele160/doom_ram/*",
    "rtems/accele160/ram_loader/manifest.py",
    "game/doom/runtime/heap.[ch]",
    "game/doom/runtime/*/api.h",
    "game/doom/runtime/startup/checkpoint_api.h",
    "loader/segmented/arena.[ch]",
    "host/accele160/doom_native/*.py",
    "host/accele160/doom_native/frame_fnv.c",
    "host/accele160/flash/run_ram_payload.py",
    "rtems/transport/card_select.py",
    "card_profiles/*",
]:
    for source in root.glob(glob):
        if source.is_file():
            target = out / source.relative_to(root)
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(source, target)

dir = out / "rtems/accele160/doom_ram"


def replace(s, a, b):
    if s.count(a) != 1:
        raise ValueError(a)
    return s.replace(a, b)


p = dir / "build_runner.py"
s = p.read_text().replace("0xC08E0000", "0xC0990000").replace('"doom2"', '"freedoom1"')
s = replace(s, "int(parts[0], 16) for row", "int(parts[0], 16) - engine_base for row")
p.write_text(s)
p = dir / "runner.ld"
p.write_text(replace(p.read_text(), "0xc07d0000", "0xc07a0000"))
p = dir / "runner.c"
s = (
    p.read_text()
    .replace("0xc08e0000u", "0xc0990000u")
    .replace("0x00710000u", "0x00660000u")
)
s = replace(s, "14604584u", str(wad.stat().st_size) + "u")
a = s.index("static const unsigned char sha[32] = {")
b = s.index("};", a)
s = (
    s[:a]
    + "static const unsigned char sha[32] = {"
    + ",".join(map(str, bytes.fromhex(ref["wad_sha256"])))
    + s[b:]
)
a = s.index("static unsigned int clock_ms(")
b = s.index("static int read_wad(", a)
s = (
    s[:a]
    + """#include "route.h"
static unsigned int logical_ms;
static unsigned int clock_ms(void) { return logical_ms; }
static int wait_ms(unsigned int n) {
    if (stopping()) return -1;
    logical_ms += n;
    return 0;
}
"""
    + s[b:]
)
a = s.index("    if (stage == 101u) {")
b = s.index("#ifdef DOOM_TRACE_STALL", a)
s = (
    s[:a]
    + """    if (stage == 101u) {
        if (key_seen < KEY_COUNT && events[key_seen][0] <= frames)
            return events[key_seen++][1];
        return 1;
    }
"""
    + s[b:]
)
s = replace(
    s,
    "    epoch = eng[ENG1_W_EPOCH];",
    """    logical_ms = 1000;
    /* Private table ranges stop before the stack and before frame staging. */
    for (i=0xc0600000u; i<0xc06d8000u; i+=4) *(volatile unsigned int *)i=0;
    for (i=0xc07a0000u; i<0xc07c7600u; i+=4) *(volatile unsigned int *)i=0;
    epoch = eng[ENG1_W_EPOCH];""",
)
s = replace(
    s,
    "if (eng[ENG1_W_FRAME_ACK] == z) {",
    "if (eng[ENG1_W_FRAME_ACK] == z) {\n            if (z >= ROUTE_END) return -1;",
)
p.write_text(s)
for n, route in [
    (640, Path("experiments/three/route.txt")),
    (2000, root / "docs/research/i960-doom-offline-profiler/tools/keys3.txt"),
]:
    pairs = []
    for item in route.read_text().strip().split(","):
        f, key = item.split(":")
        pairs.append((int(f), 2 + int(key[1:]) + (256 if key[0] == "+" else 0)))
    assert pairs == sorted(pairs, key=lambda p: p[0])
    (out / f"route-{n}.h").write_text(
        f"#define ROUTE_END {n}u\n#define KEY_COUNT {len(pairs)}u\nstatic const unsigned short events[][2]={{"
        + ",".join(f"{{{f},{k}}}" for f, k in pairs)
        + "};\n"
    )

host = out / "host/accele160/doom_native"
p = host / "wad1.py"
s = (
    p.read_text()
    .replace("14604584", str(wad.stat().st_size))
    .replace(
        "10d67824b11025ddd9198e8cfc87ca335ee6e2d3e63af4180fa9b8a471893255",
        ref["wad_sha256"],
    )
)
p.write_text(s)
p = host / "run_browser.py"
s = replace(
    p.read_text(),
    "    checked_frames = 0",
    """    expected = json.loads(Path(f"route-{stop_after_frames}.json").read_text())
    frames_ns = []
    hashes = []
    checked_frames = 0""",
)
s = replace(
    s,
    "            hash_end = time.monotonic()",
    """            actual = hashlib.sha256(frame[:64000]).hexdigest()[:16]
            if actual != expected["hashes"][current-1]:
                raise RuntimeError(f"pixel mismatch {current} {actual}")
            hashes.append(actual)
            frames_ns.append(time.monotonic_ns())
            if current == 1 or current % 50 == 0:
                print("Verified through",current,"elapsed",elapsed,"ms",flush=True)
            hash_end = time.monotonic()""",
)
s = replace(
    s,
    '                result = {"frames": last_frame,',
    """                if last_frame!=stop_after_frames or checked_frames!=last_frame: raise RuntimeError("early exit")
                result = {"frame_ns": [b-a for a,b in zip(frames_ns,frames_ns[1:])],
                          "hashes_sha256": hashlib.sha256("".join(hashes).encode()).hexdigest(),
                          "frames": last_frame,""",
)
s = replace(
    s,
    "        write(link, 4, elapsed & 0xffffffff)",
    """        if elapsed > (420000 if stop_after_frames == 2000 else 200000) or (last_frame and time.monotonic() - card_times[-1] > 15):
            shared["stop"].set()
        write(link, 4, elapsed & 0xffffffff)""",
)
s = replace(
    s,
    "    server = ThreadingHTTPServer((args.listen_host, args.port), make_handler(shared))\n    thread = threading.Thread(target=server.serve_forever, daemon=True)\n    thread.start()",
    "    # No HTTP server or live input during playback.",
)
s = replace(
    s, "        server.shutdown()\n        server.server_close()", "        pass"
)
s = replace(
    s,
    "                print(json.dumps(result, indent=2), flush=True)",
    '                print("Verified", result["frames"], result["return_word"], result["engine_return"], flush=True)',
)
s = replace(
    s,
    "            with Ram1() as link:",
    """            if Path("/proc/sys/kernel/random/boot_id").read_text().strip()!=os.environ["TEST_BOOT"]:
                raise RuntimeError("boot changed")
            if manifest["sha256"] != os.environ["TEST_SHA"]:
                raise RuntimeError("candidate changed")
            with Ram1() as link:
                if link.sequence != 0: raise RuntimeError("fresh boot required")""",
)
p.write_text(s)
