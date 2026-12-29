# Complete Doom frames and compact gzip on i960

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous IR960](ftlc053.md) · [Measurements](jt-sprint.json) · [Offline runner](../experiments/jt/sprint/run.sh)

**Gzip cleared all three targets. Doom missed 300,000 on both routes.** The new Doom code saved 4,719 and 4,084 median instructions. It also raised instruction misses by about 18% and data misses by less than 0.4%. Both optimizations remain opt-in. The compiler defaults are unchanged.

## Doom

The same 30-object mixed engine runs the two FreeDoom scripts. Exclude eight warm-up frames, then select every frame containing a 3D view. Counts include logic, rendering, masked objects, HUD and presentation. The median applies to instructions. I and D are mean modeled instruction and combined read/write data misses per complete frame. FPS is the median of three fresh PyPy replays per build and route, each computed as selected frames divided by their total host time, including frame hashing. The first round overlapped some development work. Small FPS differences warrant caution. These functional counters and host timings cannot predict board FPS.

| Route | Build | Median instructions | Below 300k | I | D | FPS |
|---|---|---:|---:|---:|---:|---:|
| 640 | IR960 sprint | 311,295 | 166/413 | 2,868 | 76,814 | 80.32 |
| 640 | Previous Swift + JT | 316,014 | 149/413 | 2,432 | 76,538 | 78.09 |
| 640 | GCC -O3 unrolled | 691,459 | 0/413 | 3,114 | 115,807 | 49.09 |
| 2,000 | IR960 sprint | 320,489 | 343/750 | 2,688 | 71,026 | 92.38 |
| 2,000 | Previous Swift + JT | 324,573 | 336/750 | 2,281 | 70,812 | 91.21 |
| 2,000 | GCC -O3 unrolled | 678,211 | 0/750 | 3,069 | 113,098 | 54.94 |

The sprint image contains 508,224 text bytes, down 6,688 from Swift + JT. Its linked span through BSS is 2,610,964 bytes. The GCC 3.3.6 patched3 control uses `-O3 -funroll-loops`, with 389,664 text bytes and an 836,320-byte span. The specialized renderer retains the previous large lighting and plane caches. Dynamic allocations are excluded from those spans.

### Six changes

The [checked lowering](../experiments/jt/sprint/lower.py) accepts only the pinned Swift + JT assembly and its fixed low-detail viewport conventions.

1. Load a queued wall command with two quad loads. Use local registers across the texture callback, retaining published globals and the public fallback.
2. Select floor-only, ceiling-only and empty wall segments before the loop. Advance the empty segment in closed form and remove a texture-coordinate move in the opaque path.
3. Enter prelit and raw vertical wall code by height. Use paired table entries and remove the last unused fraction advance.
4. Check masked post endpoints before dispatch. Use a contiguous-source strip for unit stride, inline short posts and enter the checked renderer directly for longer posts.
5. Use the projected high product directly when storing and packing horizontal steps.
6. Anchor vertical and cold unshaded plane strips at the exclusive right edge. The private code handles widths through 160. Public routines keep their generic paths.

Removing old layout padding made room for longer strips. The [order planner](../experiments/jt/sprint/place.sh) sampled the same twelve short-route views as [the earlier study](jt-auto.md). Reordering reduced misses versus the initial new layout, which averaged 3,738 and 3,655 I misses. Both final values still exceed previous IR960. The short route supplied training samples. Both routes were already used in earlier renderer development.

The [audit](../experiments/jt/sprint/record.py) checks all 2,640 frame hashes per build per round, the selected frame identities, control binaries and deterministic counters. The linked renderer suite adds 30,634 checks, 106 transition and post cases and the existing private probes. [Additional probes](../experiments/jt/sprint/probes.py) test 400 raw and unit-stride columns and 169 queue heights with framebuffer guards. Rejected variants that changed hashes were excluded.

## Gzip

The [linked RTEMS receipt](../ports/rtems/gzip/compact.json) covers four independent 4,096-byte inputs. The [cache replay](../experiments/jt/sprint/codec.py) verifies the same members, return values and per-input instruction counts with cold caches and fixed addresses. I and D below sum both directions. The functional model counts explicit multiword accesses according to emulator semantics. It omits physical bus timing.

| Build | Compress | Decompress | I | D | Code and tables, bytes |
|---|---:|---:|---:|---:|---:|
| GCC -O2 | 2,082,080 | 1,512,006 | 717 | 33,440 | 2,656 |
| GCC -O2 unrolled | 2,031,408 | 1,463,920 | 935 | 33,440 | 3,472 |
| GCC -O3 | 1,185,668 | 981,745 | 816 | 33,451 | 6,496 |
| GCC -O3 unrolled | 1,148,005 | 940,226 | 1,047 | 33,441 | 7,328 |
| Previous IR960 packed | 525,197 | 324,150 | 753 | 41,864 | 6,128 |
| IR960 compact | 473,962 | 309,434 | 839 | 36,706 | 7,264 |

Compact saves 9.76% on compression, 4.54% on decompression and 12.32% on D misses against packed. D misses fell from 24,682 to 21,009 in compression and 17,182 to 15,697 in decompression. Compression read misses rose by 472, while write misses fell by 4,145. Unrolled GCC -O3 still incurs fewer D misses overall. Compact adds 1,136 bytes and 86 I misses versus packed.

The [codec pass](../ports/rtems/gzip/jt_tuned.py) narrows the 1,024 match slots to halfwords under the encoder's 4,096-byte bound, clears them with aligned quad stores and inlines fixed-code literal writes. The CRC pass replaces the private scratch table with a constant table and processes up to four whole words per iteration before the byte tail. Callers must use the existing bounded wrappers and treat scratch contents as private. This reduces touched memory while keeping the caller allocation unchanged. Results apply only to this fixed-tree codec.

The boundary suite passed at scratch offsets 0, 4, 8 and 12 modulo 16. Each run checked 175 round trips, one external fixed block and rejection of 176 bad CRCs.

## Reproduce offline

Use the [retained study inputs](ftlc053.md), the reviewed toolchain and local Docker images. From the repository root run

```sh
bash experiments/jt/sprint/run.sh "$doom_workspace" "$rtems_workspace"
```

The runner writes a fresh directory under `build` and uses `gzip-compact` in the RTEMS workspace. Compare deterministic counters and hashes with the checked-in JSON. Timings vary with host load.
