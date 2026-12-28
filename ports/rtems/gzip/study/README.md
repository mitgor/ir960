# Jx optimization study on the 80960RS

[IR960 architecture](../../../../docs/i960/architecture.md) · [Baseline](../tuned.md) · [Experiment source](probe.py) · [Measurements by input](results.json)

**The six experiments together reduced guest instructions by 20.35% for 16 KiB of input compressed and decompressed.** The linked codec grew by 16 bytes. These are isolated transformations of the optimizing compiler's output. They leave the default compiler, the RTEMS-resident compiler and the original benchmark unchanged.

See the [JT optimization priorities](../../../../docs/i960/optimization.md) for instruction costs and manual references.

## Measurements

Each row adds one change to the row above it, starting from the optimized IR960 build at `690566c`. Counts include all four calls in each direction and the CRC table initialization on every call. Sizes include embedded tables and padding.

| Stage | Compress | Decompress | Linked bytes | Instructions saved at this step |
|---|---:|---:|---:|---:|
| GCC 3.3.6 patched3, -O3 -funroll-loops | 1,148,005 | 940,226 | 7,328 | |
| Current optimizing IR960 | 675,616 | 484,867 | 5,632 | |
| 1. Construct CRC table from two small tables | 635,036 | 444,287 | 5,664 | 81,160 |
| 2. Consume one aligned input word at a time | 602,272 | 411,523 | 5,632 | 65,528 |
| 3. Give literals a direct path through the decoder | 602,272 | 372,434 | 5,616 | 39,089 |
| 4. Walk matches with two byte pointers | 586,477 | 372,434 | 5,632 | 15,795 |
| 5. Reject a first-byte mismatch before loop setup | 551,849 | 372,434 | 5,648 | 34,628 |
| 6. Materialize booleans with conditional select | 551,849 | 372,434 | 5,648 | 0 |

The final experiment used 18.32% fewer compression instructions and 23.19% fewer decompression instructions than current IR960. Against unrolled GCC -O3 the reductions were 51.93% and 60.39%. All four GCC controls and the resident compiler reproduced their earlier results. The [shared codec](../codec.c) uses a single fixed-Huffman DEFLATE block. These workload-specific changes do not predict general C compiler speed or GNU gzip throughput.

### What transferred from the manuals

- **CRC construction and input.** The tuned image spent 90,112 instructions in the table generation loop and 237,568 in the main CRC loop. The first experiment exploits the linearity of the eight CRC steps over XOR. It reconstructs all 256 entries from two 16-word tables and still writes the entire scratch table. The second uses the codec's aligned little-endian word buffer, combines four bytes with the CRC in one XOR and retains four dependent table updates. The scalar path handles short tails. The new word loop puts an independent instruction between each load and its first use. The approach requires the codec's disjoint, nonvolatile buffers.
- **Decode.** The fixed tree yields symbols 0–287. A single `bbs 8` separates literals from the end marker, lengths and reserved symbols. The common path falls through. Bounds, end-marker and invalid-symbol checks remain. This is safe because the table generator constrains the symbol range.
- **Match.** `cmpo` and `sell` compute the smaller of 258 and the remaining length. The two pointers advance with simple byte loads. This saves work for long matches but initially raised compression on noise from 235,458 to 257,007 instructions. Keeping the current byte live from hashing lets most failed candidates leave before loop setup. That reduced noise to **226,257**. Apply stages 4 and 5 together. The early check assumes the hash table cannot alias the input and that at least three input bytes remain, as established by the enclosing block.
- **Select.** The last probe replaces five static `test<cc>` sites with `sel<cc> 0,1,dst`. The two images have distinct hashes and identical dynamic instruction counts. The Jx manual gives a reason to try this in a speed-oriented backend. Only hardware timing can establish the benefit here.

## Reproduce offline

Use the directory from the [tuned RTEMS run](../tuned.md#reproduce-offline). From the repository root run

```sh
ports/rtems/gzip/study/run.sh "$out"
```

The [runner](run.sh) checks the baseline receipt and assembly hash. It creates separate `jx-*` directories, assembles each cumulative variant, runs the [boundary checks](../boundaries.py) and measures each new RTEMS image on the stock and instrumented board emulator. Each stage passes 47 round trips, one external member and 48 bad CRC tests in the functional interpreter. The board benchmark checks identical bytes on the four inputs and independently decompresses the streams with system gzip and Python zlib. Each directory retains the full per-image receipt. The combined receipt records assembly and image hashes, code size and per-input instructions.

This study uses the same inputs for tuning and measurement. Before promoting a change, check independent corpora, the relevant alias and alignment assumptions and the impact on the 4 KiB direct-mapped data cache. The experiments measure guest work. The board emulator does not model JT execution cycles.
