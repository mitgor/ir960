# FTLC 0.5.3 port and offline emulator comparison

[All studies](../docs/improvements.md#all-studies-in-order) · [Raw measurements](ftlc053.json) · [Runner](../experiments/ftlc053/run.sh)

**The exporter upgrade improves scalar test cases and preserves the existing workload binaries.** Against IR960 `166ec84`, both Doom images, the packed gzip codec and both measured RTEMS kernel payloads were byte-identical. The difference in host FPS between exporters is run-to-run variation. There is no measured workload speedup from the upgrade.

## Compiler changes

The [frontend pin](../ftlc.rev) moves from FTLC 0.4.28 to [0.5.3](https://github.com/rysana-os/ftlc/tree/48c7655ab593d9dcc4db158b709341d89e688f54). The wasm32 reactor exporter inherits scalar comparison folding, changes to alias analysis and value numbering, earlier loop-bound simplification and overflow checks in full unrolling. The C-to-IR pipeline stays at `-O2`. FTLC's level-three state-machine threading and native Apple Silicon code generation have no role in these results.

The [exporter patch](../volatile.patch) keeps volatile access widths distinct from atomics and retains IR960 unroll controls. The new FTLC switch table pass produced an unresolved `GlobalAddr #-1` for the ten-case probe. The exporter now skips this conversion and requests branch lowering for residual switches. Other unsupported IR remains subject to validation. Separate builds keep [external globals mutable](../experiments/ten/module.patch) and apply [i960 GCC record alignment](../ports/rtems/ten/layout.patch) for RTEMS. Existing module review hashes were unchanged.

[Scalar probes](../experiments/ftlc053/probe.c) used 260 inputs per function, including all bytes and four wider boundary values. The previous JT exporter used 8 instructions for a paired equality and 10 for a pair of ranges. The port used **6 and 7**. The switch now runs in 14–17 instructions. The previous exporter left an unsupported Switch operation. The seven standard kernels passed 540 differential cases per backend with unchanged default and JT assembly. The text IR hash changed, including runtime global numbering.

## Doom

Doom uses the same v20 base and 30 substitutions, Freedoom WAD, low-detail viewport and link order as the [JT data study](jt-data.md). General JT recompiles the 30 functions in 29 objects. Swift + JT recompiles its five ordinary JT objects and retains the specialized renderer objects. GCC 3.3.6 patched3 controls were replayed from the same archive. The private Swift data-layout experiment remains off.

The table covers **complete 3D frames** after eight warm-up frames, with 413 selected on the 640-frame route and 750 on the 2,000-frame route. Instructions are medians. I and D are mean instruction and combined data misses per selected frame. Text includes alignment. FPS is the median of two aggregate host-emulator rates in opposite run orders. Frame hashing is enabled. Every frame hash, the selected frame indices and deterministic counters were checked. Host scheduling and simultaneous build activity can affect these short timings.

| Build | Route | Text B | Instructions | I | D | FPS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GCC -O2 | 640 | 386,064 | 788,214 | 2,706 | 115,549 | 48.44 |
| GCC -O2 unrolled | 640 | 389,632 | 701,602 | 3,035 | 116,150 | 49.72 |
| GCC -O3 unrolled | 640 | 389,664 | 691,459 | 3,114 | 115,807 | 50.80 |
| Prior JT | 640 | 387,872 | 644,116 | 1,839 | 86,591 | 53.68 |
| Port JT | 640 | 387,872 | 644,116 | 1,839 | 86,591 | 53.78 |
| Prior Swift + JT | 640 | 514,912 | 316,014 | 2,432 | 76,538 | 80.89 |
| Port Swift + JT | 640 | 514,912 | 316,014 | 2,432 | 76,538 | 80.37 |
| GCC -O2 | 2,000 | 386,064 | 765,281.5 | 2,769 | 113,261 | 52.78 |
| GCC -O2 unrolled | 2,000 | 389,632 | 692,174.5 | 2,992 | 113,336 | 54.37 |
| GCC -O3 unrolled | 2,000 | 389,664 | 678,211 | 3,069 | 113,098 | 56.50 |
| Prior JT | 2,000 | 387,872 | 626,044 | 1,727 | 82,585 | 59.86 |
| Port JT | 2,000 | 387,872 | 626,044 | 1,727 | 82,585 | 59.72 |
| Prior Swift + JT | 2,000 | 514,912 | 324,573 | 2,281 | 70,812 | 93.55 |
| Port Swift + JT | 2,000 | 514,912 | 324,573 | 2,281 | 70,812 | 94.74 |

## Gzip

The [fixed-tree codec](../ports/rtems/gzip/README.md) processes four 4,096-byte inputs. Each direction starts with cold caches for every input at fixed addresses. Counts sum over inputs. All output bytes, return values and per-input instructions were checked. IR960 uses the packed JT specialization. The results apply to this bounded codec test.

| Build | Text B | Encode instructions | I | D | Decode instructions | I | D |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GCC -O2 | 2,656 | 2,082,080 | 374 | 21,573 | 1,512,006 | 343 | 11,867 |
| GCC -O2 unrolled | 3,472 | 2,031,408 | 470 | 21,573 | 1,463,920 | 465 | 11,867 |
| GCC -O3 | 6,496 | 1,185,668 | 465 | 21,584 | 981,745 | 351 | 11,867 |
| GCC -O3 unrolled | 7,328 | 1,148,005 | 580 | 21,566 | 940,226 | 467 | 11,875 |
| Prior IR960 | 6,128 | 525,197 | 373 | 24,682 | 324,150 | 380 | 17,182 |
| Port IR960 | 6,128 | 525,197 | 373 | 24,682 | 324,150 | 380 | 17,182 |

The port retains lower instruction counts than GCC -O3 with unrolling in both directions. Its data misses are higher, especially during decode.

## RTEMS 4.6.6

Each pair uses the same GCC startup and kernel configuration. The IR960 builds replace [ten functions](../ports/rtems/ten/README.md) with the [tuned versions](../ports/rtems/nine/README.md). The instruction and text columns cover the whole bounded kernel. The selected columns cover only those ten functions. All kernel reports and entry counts matched the archived controls, and 941 direct probes passed per implementation.

| Build / base | Instructions | Text B | I | D | Selected instructions | Selected B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GCC / -O2 | 144,450 | 23,168 | 668 | 44,758 | 35,624 | 1,216 |
| Prior IR960 / -O2 | 114,456 | 23,200 | 667 | 44,758 | 5,630 | 1,248 |
| Port IR960 / -O2 | 114,456 | 23,200 | 667 | 44,758 | 5,630 | 1,248 |
| GCC / -O2 unrolled | 79,657 | 25,936 | 708 | 44,765 | 22,882 | 1,472 |
| Prior IR960 / -O2 unrolled | 62,405 | 25,712 | 692 | 44,767 | 5,630 | 1,248 |
| Port IR960 / -O2 unrolled | 62,405 | 25,712 | 692 | 44,767 | 5,630 | 1,248 |

I and D denote instruction and combined data misses for the entire measured interval. The [private sim5 instrumentation](../experiments/ftlc053/rtems.py) records kernel instruction starts and explicit load/store addresses. The cold trace model uses 16 KiB two-way LRU instruction cache and 4 KiB direct-mapped data cache, both with 16-byte lines. Each touched data word is counted separately with word validity on reads and no write allocation. It omits implicit register-frame traffic and peripheral timing. Doom and gzip retain their existing functional cache models. Compare misses within each workload. These are emulator observations with no physical board timing.

## Reproduce offline

Use the [local toolchain and images](../docs/benchmarks.md) and retained workspaces from the previous JT data and packed gzip studies. The RTEMS directory must contain the ten-function controls, tuned kernel, gzip-fast inputs and cache links. Preserve a copy of the previous standalone exporter to run the optional paired scalar test. The recorded build used the verified Linux arm64 bootstrap from 0.4.28 to compile pinned 0.5.3 source. The build also accepts the 0.5.3 release checksum.

```sh
export IR960_OFFLINE=1
export FTLC_BOOTSTRAP="$I960_WORK/src/ftlc/ftlc-a64-linux"
tools/build-frontend.sh
IR960_MODULES=1 tools/build-frontend.sh
IR960_RTEMS=1 tools/build-frontend.sh
./run.sh | diff -u results/current.json -
bash experiments/jt/run.sh
bash experiments/ftlc053/run.sh "$DOOM_BUILD" "$RTEMS_BUILD"
bash experiments/ftlc053/probe.sh "$(mktemp -d "$PWD/build/probe.XXXXXXXX")" "$PREVIOUS_FRONT"
```

The timing runs began while the switch fallback was being tested. Rebuilding with the final patch reproduced every timed image byte for byte. The runner writes a fresh directory under build. It checks compatibility with the archived images and counters before writing results.json. A later code-changing experiment needs its own review and measurements.
