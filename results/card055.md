# IR960 0.5.5 on the AcceleRAID 160

[All studies](../docs/improvements.md) · [Emulator study](ftlc055.md) · [RAM1 experiments](../experiments/ftlc055/card/)

The HP Z400 enumerated one unbound Mylex AcceleRAID 160 in Slot 5. The native RTEMS status was PASS and RAM1 was idle. These are returning application payloads for the existing RTEMS image. No flash writes, driver changes or replacement RTEMS kernels.

## gzip

[Timing receipt](card055/gzip.json) · [Harness](../experiments/ftlc055/card/bench.c)

| Four 4 KiB inputs | IR960 | GCC 3.3.6 -O3 unrolled | Speedup | Time saved |
|---|---:|---:|---:|---:|
| Encode | 31.57 ms | 44.45 ms | 1.41× | 29.0% |
| Decode | 16.85 ms | 40.90 ms | 2.43× | 58.8% |

Each value is the median of four timed batches divided by 12 repetitions. Every repetition processes repeats, C source, compiler binary and noise in that order. Both codecs ran in the same 110,592-byte RAM1 payload at the stock cache settings. The two 7,328-byte code sections start 16 KiB apart. IR960 ran first in rounds one and four and GCC in rounds two and three.

Before timing, the card compared every encoded byte with its reference member and every decoded word with its input. The timed loops checked lengths and decode status. Buffer sentinels remained intact. The RAM1 result was `0x96010555`. The interpreter ran the low-address version of the payload in 140,024,020 steps before upload.

The Linux host timed phase changes by polling RAM1 through BAR0. The sample gaps at markers were about 0.36 ms against batch lengths of 202–534 ms. Timings exclude payload transfers and warmup. These are host observations of the board running the code. No physical instruction or cache counters were sampled. The previous and current IR960 codec assembly was identical in the [emulator study](ftlc055.md), so there is only one IR960 hardware variant.

## Doom on the 80960RS

The card ran the patched GCC 3.3.6 `-O3 -funroll-loops` build on the short and long scripts first, then IR960 from `119c3db` in the same order. Both variants use the [mixed v20 Doom benchmark](ftlc055.md) with the same Freedoom1 WAD and fixed input and clock scripts at 320 × 200. The variants share supporting engine code. Each trial starts on a fresh boot with a single RAM1 owner. The headless host process runs independently of SSH.

**IR960 delivered 32.8% more complete 3D frames per second on the short route and 32.4% more on the long route.** The 2026-12-30 comparison has one completed run per build and route. The percentages use unrounded rates.

| Route | Included frames | GCC FPS | IR960 FPS | IR960 gain |
|---|---:|---:|---:|---:|
| 640, complete 3D | 413 | 16.18 | 21.49 | 32.8% |
| 2,000, complete 3D | 750 | 16.80 | 22.24 | 32.4% |
| 640, full window | 632 | 17.88 | 24.94 | 39.5% |
| 2,000, full window | 1,992 | 19.96 | 29.44 | 47.5% |

All 5,280 delivered frames passed both checks, including warm-up. Each run made 5,047 WAD reads, returned RAM1 `0x9601b001` and engine `0x454e4702`, and restored PIATVR to `0xc0000000`. The table links to the original host receipts.

| Run | Complete 3D time | Mean per 3D frame | Full window time |
|---|---:|---:|---:|
| [GCC 640](card055/doom-o3-640.json) | 25.527 s | 61.81 ms | 35.349 s |
| [GCC 2,000](card055/doom-o3-2000.json) | 44.642 s | 59.52 ms | 99.824 s |
| [IR960 640](card055/doom-port-640.json) | 19.219 s | 46.53 ms | 25.344 s |
| [IR960 2,000](card055/doom-port-2000.json) | 33.729 s | 44.97 ms | 67.662 s |

### Timing method

The host timestamps each frame after reading 65,536 bytes over PCI, checking the card's FNV and comparing the first 64,000 bytes against the reference pixel digest. The owner acknowledges each verified frame so that the card can reuse the staging pages. FPS includes the card workload, WAD service, synchronization, frame transfer and host verification. These delivery rates depend on the host and transport. They do not measure isolated renderer speed or physical instruction and cache counters.

Both rates exclude startup and frames 1–8. Divide the number of included frames by the sum of their delivery intervals. The full window includes all remaining frames, including menus. Complete 3D FPS uses only intervals ending on a frame that rendered a view in the matching emulator trace. The selected frame numbers agree between builds. [Recalculate the rates](../experiments/ftlc055/card/README.md#recalculate-hardware-fps) from the recorded intervals without a card.

### Memory layout and earlier failure

[First hardware attempt](card055/doom-first-attempt.json) · [Link layout](../experiments/ftlc055/card/doom/link.py) · [Replay](../experiments/ftlc055/card/doom/replay.py)

The benchmark uses the same mixed v20 image and Freedoom input as the [prior emulator runs](ftlc055.md). The existing native Doom II runner leaves 851,968 bytes for a cached engine. The optimized image needs 2,602,516 bytes including common symbols. The test linker moves seven zero-initialized IR960 tables to two lower-bank regions. The upper engine occupies 1,556,484 bytes. Both compiler variants use the same arena, logical clock, bounded input script, transport and per-frame checks. The extra IR960 tables are outside the temporary upper cache map. This layout can change performance relative to the emulator.

| Region | Start | End exclusive |
|---|---|---|
| Three IR960 tables | `c0600000` | `c06d8000` |
| Private stack | `c06e0000` | `c06f0000` |
| Runner including its BSS | `c0710000` | `c07a0000` |
| Four IR960 tables | `c07a0000` | `c07c7600` |
| Frame staging window | `c07d0000` | `c07f0000` |
| Cached engine reservation | `c0810000` | `c0990000` |
| Heap arena | `c0990000` | `c0ff0000` |

Both low-address engine replays matched the reference pixel hashes on the 640- and 2,000-frame scripts using 4 KiB WAD reads. Each required 6,466,432 bytes in the interpreter allocator. The replay uses the profiler's hooks, so it does not validate physical PCI transport, real heap placement or cache-map transitions.

The first IR960 card trial reached at least frame 297 with matching frame and acknowledgement counters, 5,047 completed WAD requests and no ENG1 error in the last observed snapshot. The host checks the full frame FNV and the first 64,000 bytes against the emulator pixel hash before each ACK. The owner later stopped on a WAD sequence mismatch. Subsequent PCI configuration reads returned all ones for both identity and PIATVR. The last snapshot gives a lower bound on progress. Neither the cause nor the final RAM1 return is known. The FPS comparison excludes this incomplete run. After recovery the same IR960 image (SHA-256 starting `7d11234d94c9`) completed all 640 frames. That successful retry leaves the original failure unexplained.
