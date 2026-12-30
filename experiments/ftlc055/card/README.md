# AcceleRAID 160 RAM1 experiments

[Evidence](../../../results/card055.md) · [Input build](../run.sh)

These experiments target the existing native RTEMS RAM1 service on the single unbound AcceleRAID 160 in Slot 5. They do not install firmware. The Doom hardware experiment is under investigation after a PCI failure. The scripts below build and test locally. No SSH or reboot is part of the build.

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
