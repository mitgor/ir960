# AcceleRAID 160 RAM1 experiments

[Evidence](../../../results/card055.md) · [Input build](../run.sh)

These experiments target the existing native RTEMS RAM1 service on the single unbound AcceleRAID 160 in Slot 5. They do not install firmware. See the evidence for the earlier interrupted trial and the successful retry. The scripts below build and test locally. No SSH or reboot is part of the build.

Use the i960 checkout at `86bc7e6f` as `I960_ROOT`, the local reproduction workspace as `I960_WORK` and the [FTLC 0.5.5 study](../../../results/ftlc055.md) output as `STUDY`. Run from the IR960 project root with cached toolchain images and Python, PyPy and Docker available.

```sh
export PYTHONPATH=.
card=experiments/ftlc055/card
out=$(mktemp -d "$PWD/build/card.XXXXXXXX")
bash "$card/build.sh" "$out" "$STUDY/rt/codec"
bash "$card/doom/build.sh" "$out/doom" "$STUDY/timed"
```

The gzip payload uses the native project's private stack entry and the two exact codec objects. The build verifies four gzip members using the Python standard library, generates a reference header and runs a low-address copy in the functional interpreter. The hardware image is fixed to `0xc0710000` and has its own manifest. Control word 40 reports the phase. The first interval is warmup. The remaining 16 intervals alternate encode and decode with both compiler variants. The host-side [measurement tool](measure.py) requires a project checkout, a matching boot ID and payload digest. Its default mode checks the live device and restores the PCI window without uploading. An explicit live run consumes the current RAM1 session.

The Doom builder links the exact timing objects at model and card addresses. It verifies all changed words are address relocations and checks the frame hashes before packaging. It copies the native host and runner sources into the build directory, sets the bounded key and clock script, pins Freedoom, and removes the HTTP server. The model executes the relocated engine and the existing profiler callbacks. The hardware runner also exercises the native launcher, heap, WAD page service and frame transport. No WAD or engine binary is included here.

## Recalculate hardware FPS

Run the first command from the IR960 project root using only the tracked receipts. The second command also derives the frame ranges from the original timing traces and checks every frame number and the combined pixel digest.

```sh
python3 experiments/ftlc055/card/doom/summary.py
python3 experiments/ftlc055/card/doom/summary.py "$STUDY/timed"
```

Each completed receipt has a boot ID, RAM1 payload digest, two return codes, WAD and frame digests, and one fewer delivery interval than frames. The first interval measures delivery from frame 1 to frame 2. Intervals ending on frames 9 through the end define the full window. The 3D subset uses intervals ending on a frame that rendered a view, even if the previous frame did not. The [range list](doom/summary.py) is inclusive. Divide frame count by total seconds in the chosen intervals.

## Live run conditions

The host uses the native RAM1 owner with the generated headless script. Use a single unbound card with a passing native RTEMS check, baseline PIATVR and an idle RAM1 sequence of zero. Each run consumes one boot. Verify the SHA-256 of the candidate image against its local manifest before upload and verify that the host restored PIATVR after return. Hold the exclusive transport lock for the entire run. The native owner acquires it internally. Use an independent process on the Linux host so that a broken SSH session does not close the owner.

For each of `o3-640`, `o3-2000`, `port-640`, `port-2000` the host working directory is the staged Doom build directory. The owner requires `TEST_BOOT` and `TEST_SHA` from the checked boot and manifest. Run with `--cache-upper --engine-cached --frame-fnv-lib ./libframe_fnv.so`, the pinned Freedoom1 WAD, the matching runner image and manifest, `--html /dev/null`, a unique output directory, and `--stop-after-frames` equal to the route length. The 2,000-frame script allows 420 seconds for the run, while the 640-frame script allows 200. Both request STOP after 15 seconds without a new frame once playback has started. Do not retry on a pending session or use a partial log to calculate FPS.
