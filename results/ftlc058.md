# FTLC 0.5.8 compiler port

[All studies](../docs/improvements.md) · [Verification script](../experiments/ftlc058/verify.sh) · [Compiler handoff](../docs/compiler-handoff.md)

## What changes in the compiler

IR960 now pins [FTLC 0.5.8](https://github.com/rysana-os/ftlc/tree/5028e2fc99af1d34d73efc2f833dcba5f1f20f1d). The port includes the changes since [0.5.5](ftlc055.md). The upstream license is unchanged.

- The scalar optimizer recognizes more unsigned intervals and constant products, refines bounds after selections, and handles more narrow loop-carried values. The [range probe](../experiments/ftlc058/range.c) previously failed IR960 validation for a select with a compound predicate. It now generates a subtract, one unsigned comparison and a conditional select. The i960 interpreter passed 16,408 cases including 0, both limits and values near unsigned wrap.
- Upstream [0.5.7](https://github.com/rysana-os/ftlc/blob/0.5.7/docs/changes/v0.5.7.md) changed the wasm32 host interface to 32-bit pointer parameters and results. The [export patch](../export.patch) retains 64-bit **IR address types** so a pointer remains distinguishable from an integer. The physical i960 ABI still uses 32-bit pointers. The internal argument, result and volatile validation rules remain in force.
- The [0.5.8 release](https://github.com/rysana-os/ftlc/blob/0.5.8/docs/changes/v0.5.8.md) improves source-file isolation and desktop shared libraries. IR960 uses the scalar frontend. The desktop loader, AArch64 packed-byte pass and SIMD instructions do not run on the 80960RS.
- Two Doom functions, `R_RenderSegLoop` and `R_StoreWallRange`, changed only SSA numbering. The [review](../experiments/ftlc058/review.py) accepts their exact new or historical digests. The verification script also checks every normalized definition and use in both bodies.
- For the reviewed gzip benchmark only, [front.sh](../ports/rtems/gzip/front.sh) sets `IR960_REVIEWED_GZIP` to keep the previous cold-call and unsigned-range decisions. Otherwise FTLC inlines a constant symbol and changes decode branches that the hand-tuned lowering matches exactly. Both optimizations remain enabled for ordinary compilation. The existing codec checks still reject any unreviewed output.

The seven exported kernels retained their assembly hash. All 29 general Doom objects and the linked mixed renderer matched 0.5.5 byte for byte, as did the reviewed gzip and nine RTEMS assembly files. Automatic, 4× and 8× unroll probes passed, including 100,000 mandatory tail transfers each. These comparisons establish code identity. They provide no evidence of a hardware FPS gain from the compiler update alone.

## Standalone verification

The [default](ftlc058/default.json) and [JT](ftlc058/jt.json) runs each passed 540 differential checks per backend. Relative to the [earlier default](current.json) and [JT](jt-copy.json) reports, only the full `input.ir` fingerprint changed. All assembly hashes, counts and linked spans matched. The default assembly SHA-256 is `a84c3b432464e8f33f2cf3effe8ac960fb4eba84c875841fab2d80c808a1ad6c`. Both JT modes produced identical reports and checked 728 calls and 4,096 volatile accesses each. The extended mode also checked 16 fill offsets.

Use the [offline setup](../docs/compiler-handoff.md#first-checks) and run `bash experiments/ftlc058/verify.sh` without arguments for the scalar exporter and unsigned probe. The JT checks need the resulting exporter. No game or RTEMS files are required.

## Optional integration check

The [previous study](ftlc055.md#reproduce-offline) supplies the frozen workload builds and the old study directory. Set `I960_WORK` and `I960_ROOT` as for that study. Use absolute paths to those inputs and a new output directory.

```sh
bash experiments/ftlc058/verify.sh "$DOOM_BUILD" "$RTEMS_BUILD" "$OLD_STUDY" build/port058-check
```

The comparison also rebuilds the module and RTEMS exporters. It checks seven reviewed function bodies, both linked controls, 29 general objects, gzip assembly and nine kernel files. The mixed image `port.o` retained SHA-256 `53373845903bfada447a9f0a8ff90ce528cc0f6804e3c5eac7868cf106d79aab`. Use the original report for instructions, modeled cache misses and timing.
