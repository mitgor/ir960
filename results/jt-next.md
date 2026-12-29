# Six IR960 JT optimizations and the 300,000-instruction target

[All studies](../docs/improvements.md) · [Previous IR960](jt-compact.md) · [Raw results](jt-next.json) · [Offline runner](../experiments/jt/next/run.sh)

**Both routes passed.** The 640-frame script reached 291,222 instructions and 91.89 emulator FPS. The 2,000-frame script reached 299,481 and 108.67 FPS. The longer route cleared the median target by only 519 instructions. Its two middle frames determine the median, and 374 of 750 frames still took at least 300,000 instructions.

The baseline is IR960 at `a0fb296`, timed again in the same session. GCC throughout means patched i960 GCC 3.3.6 with `-O3 -funroll-loops`. The builds include specialized late assembly transformations for reviewed inputs. The general [`--jt-next` option](../docs/compiler.md#experimental-jt-extensions) is experimental and leaves both default compilation and ordinary `--jt` unchanged.

## Complete Doom 3D frames

The offline emulator runs the same Freedoom WAD, mixed v20 engine and two key scripts as the previous study. Discard eight warm-up frames and select every subsequent frame calling `R_RenderPlayerView`. Charge the entire frame, including game logic, HUD and presentation. Both routes were used during development.

Instructions are medians. I and D are mean misses per selected frame, with data reads and writes summed before rounding. The model uses a 16 KiB two-way instruction cache and 4 KiB direct-mapped data cache with 16-byte lines. FPS is the median of three fresh PyPy processes per build and route. Each rate divides the selected frame count by total selected host time, including hashing. Build order changed each round. Host load affects these timings. Hardware cycles and physical card FPS remain unmeasured.

| Script | Build | Instructions | Below 300k | I | D | FPS | Three FPS trials |
|---|---|---:|---:|---:|---:|---:|---|
| 640 | IR960 retained | 291,222 | 218/413 | 2,481 | 74,730 | 91.89 | 87.15 / 93.18 / 91.89 |
| 640 | IR960 previous | 298,214 | 208/413 | 2,326 | 76,208 | 87.58 | 84.36 / 90.77 / 87.58 |
| 640 | GCC | 691,459 | 0/413 | 3,114 | 115,807 | 52.63 | 49.56 / 52.63 / 52.65 |
| 640 | Full-height trial | 290,704 | 218/413 | 2,783 | 75,021 | 89.58 | 85.04 / 92.49 / 89.58 |
| 2,000 | IR960 retained | 299,481 | 376/750 | 2,321 | 69,347 | 108.67 | 100.11 / 108.67 / 108.82 |
| 2,000 | IR960 previous | 311,357 | 353/750 | 2,176 | 70,761 | 102.38 | 98.96 / 105.15 / 102.38 |
| 2,000 | GCC | 678,211 | 0/750 | 3,069 | 113,098 | 58.61 | 57.15 / 59.85 / 58.61 |
| 2,000 | Full-height trial | 299,612.5 | 376/750 | 2,672 | 69,446 | 104.25 | 99.58 / 107.90 / 104.25 |

| Change from previous IR960 | 640 | 2,000 |
|---|---:|---:|
| Median instructions | −2.34% | −3.81% |
| Median FPS | +4.92% | +6.14% |
| I misses | +6.66% | +6.62% |
| D misses | −1.94% | −2.00% |
| I and D misses combined | −1.68% | −1.74% |

The retained build won all six paired FPS comparisons. **Instruction misses regressed** on both routes. Fewer data misses offset the increase in total events, though individual miss penalties can differ. The linked text grew from 496,256 to 500,608 bytes. GCC used 389,664 bytes. The two retained 90th percentiles were 394,487 and 434,426 instructions.

## What changed

| Optimization | General compiler | Application in the measured builds |
|---|---|---|
| Strength reduction | Fold a scaled temporary and an addition into indexed address generation. | Compute final flat-wall accumulators once and compare gzip copy pointers against an end address. |
| Cross-block register allocation | Carry argument and return preferences through compatible phi nodes subject to interference and call constraints. | Keep sprite invariants in registers across posts. Retain gzip hash constants across collision paths. |
| Redundant memory operations | Forward exact full words in straight-line code. Forget facts at aliases, control flow and clobbers. | Reuse the first matching visplane with a full key check, retain edge coordinates and avoid repeated literal loads. |
| Profile-guided placement | Form fall-through chains in descending hot-edge order when given measured counts. | Use the [link-order search](../tools/cache_order.py) with six seeds and twelve short-route views. Seed 960 scored 31,881 modeled training misses against 41,228 in input order. |
| Bounded unrolling | Limit constant countdown loops using a conservative code size estimate and an exact trip divisor. | Use bounded RTEMS initialization loops, a shared 160-pixel span and empirically chosen 52-row lit and 44-row raw wall strips. |
| Packed memory operations | Combine contiguous zero bytes into aligned words, with byte fallback and scalar tails. | Convert palette entries in groups, clear clipping arrays with quad stores and rotate the gzip decoder's word registers. |

The [general passes](../jt_next.py) and [allocator](../ir960.py) can run without the platform tree. On the seven standalone kernels the results matched [ordinary JT](jt-copy.json) exactly. Both modes passed 540 cases per backend, 728 additional calls and 4,096 volatile accesses. The new mode also passed 16 guarded fill offsets.

The Doom study reuses the 30-object link. [Renderer generation](../experiments/jt/next/doom.py) and [hot paths](../experiments/jt/next/hot.py) specialize projection, edges, sprites and wall scaling. Six replacement symbols override weak definitions in a private copy. [Three more inner loops](../experiments/jt/next/loops.py) redirect one instruction each in the pinned relocatable object for palette conversion, animation updates and clip clearing. These depend on that object's exact layout. The build checks input hashes, opcodes, branch ranges and relocation sites. Original code remains counted in size. No input scripts, presentation steps or frame checks were removed.

The [audit](../experiments/jt/next/record.py) matched all 2,640 frame hashes per build per round, selected identical frame IDs, verified deterministic counters, and matched both prior control images to the archive. Both experimental objects reproduced byte for byte. The linked checks covered 30,634 renderer cases, 106 additional cases, private probes and 5,881 earlier differential cases including 1,600 scales. Wall tests intercept both absolute and relative scale entries. Another [577 checks](../experiments/jt/next/probes.py) exercised the three redirects, including all widths from 0 to 320 and guarded buffers.

## Gzip

The [fixed-block codec](../ports/rtems/gzip/codec.c) processes four 4,096-byte inputs per direction, covering repeats, source, binary and deterministic noise. Instructions and cache misses are totals for codec calls. The emulator checks the new payload and the replay compares the archived controls at matched buffer addresses with cold caches. Code includes inline tables. Each of four scratch offsets passed 175 round trips, one external member and 176 bad CRCs.

| Build | Bytes | Encode instructions | I | D | Decode instructions | I | D |
|---|---:|---:|---:|---:|---:|---:|---:|
| IR960 retained | 7,328 | 456,959 | 424 | 20,649 | 308,402 | 421 | 15,699 |
| IR960 previous | 7,264 | 473,962 | 427 | 21,009 | 309,434 | 412 | 15,697 |
| GCC | 7,328 | 1,148,005 | 580 | 21,566 | 940,226 | 467 | 11,875 |

Encoding saved 17,003 instructions and 360 data misses. Decoding saved 1,032 instructions at the cost of nine extra instruction misses and two extra data misses. GCC still has fewer decoder data misses.

## RTEMS

The bounded Accele160 test uses a fresh unrolled GCC kernel and two relinks replacing the same ten functions. The [instrumented sim5 emulator](../experiments/ftlc053/rtems.py) counts kernel execution from entry through return, starting with cold caches and tracking explicit guest memory operations. Each IR960 build passed 941 direct probes. Entry counts matched GCC. Gzip and RTEMS have no frame rate metric.

| Build | Kernel instructions | Ten functions | I | D | Kernel text bytes | Ten functions bytes |
|---|---:|---:|---:|---:|---:|---:|
| IR960 retained | 61,057 | 4,384 | 690 | 44,749 | 25,904 | 1,568 |
| IR960 previous | 62,303 | 5,630 | 678 | 44,749 | 25,584 | 1,248 |
| GCC | 79,535 | 22,862 | 693 | 44,751 | 25,776 | 1,440 |

[Workspace clearing and chain setup](../experiments/jt/next/work.py) saved 1,246 whole-kernel instructions. The increase of 320 text bytes cost 12 instruction misses. Data misses were unchanged.

## Decisions for future work

- **Reject an FPS loss on either route.** The runner exits unsuccessfully if the candidate loses median complete-frame FPS to previous IR960 on either script. Keep the prior image in that case. Record every timing round and recheck close results. These comparisons evaluate whole builds. They do not establish an independent speedup for every pass.
- **Skip the 200-row wall configuration.** It saved 518 median instructions on the short script compared with the retained build, yet lost all six paired FPS comparisons against it. Its 504,064 text bytes and 2,783 / 2,672 instruction misses per frame make it a poor trade. It remains a comparison target only. The configurations also differ in angle setup and span tails, so the trial cannot isolate unrolling alone.
- **Avoid larger lighting tables without new evidence.** The exploratory expansion added 343,040 bytes and changed the two route medians by +177 and −30 instructions against its immediate prototype. It was discarded before final timing.
- **Keep the paired decoder for this corpus.** The shorter variant saved 64 bytes and six decode instruction misses, but added 609 decode instructions and 356 encode data misses relative to the retained build. Retest on independent inputs before generalizing.

## Offline reproduction

Use the retained [Doom workspace](jt-compact.md#offline-reproduction) and RTEMS study directory containing `ten`, `nine`, `gzip-compact`, `gzip-fast`, `cache` and the boot files. The sibling i960 checkout supplies the profiler, platform sources and board emulator. Use the local toolchain, cached Docker image, PyPy and Python. Docker runs with networking disabled. No WAD or third-party build trees are included.

```sh
python3 -m unittest discover -s tests
IR960_PYTHON=pypy3 bash experiments/jt/run.sh --jt-next
bash experiments/jt/next/run.sh "$DOOM_BUILD" "$RTEMS_BUILD"
```

The runner writes a fresh directory under `build`. Read `timed/results.json` there. The saved [JSON](jt-next.json) includes individual timings, per-route decisions, frame identity digests, code sizes, separate read and write counts and the placement search. In the Doom records `compact` is the prior image, `full` is the rejected trial and `next` is the retained image.
