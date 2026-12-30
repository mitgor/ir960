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

## Doom hardware bring-up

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

The first IR960 card trial reached at least frame 297 with matching frame and acknowledgement counters, 5,047 completed WAD requests and no ENG1 error in the last observed snapshot. The host checks the full frame FNV and the first 64,000 bytes against the emulator pixel hash before each ACK. The owner later stopped on a WAD sequence mismatch. Subsequent PCI configuration reads returned all ones for both identity and PIATVR. The last snapshot gives a lower bound on progress, not the exact failure frame. Neither the cause nor the final RAM1 return is known. Exclude this trial from FPS comparisons.

The next control is the GCC 640-frame image with the same checks after recovery. Keep the failed trial separate. For a completed run, use successive host timestamps after each frame has been transferred and checked. Select intervals ending on the reference 3D frames after eight warm-up frames. This gives verified delivery FPS, including PCI transfer and host checks.
