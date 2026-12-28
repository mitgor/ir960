# Ten more Doom engine functions on the i960 emulator

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous · three](three.md) · [Next · four](four.md) · [Raw data](next.json)

On 2026-12-27 IR960 compiled ten more engine functions from the [previous 20-function image](three.md). The new ten executed **9.54% fewer instructions on the 2,000-frame replay and 11.60% fewer on the 640-frame replay** than the same functions built by optimized GCC. With the earlier substitutions held fixed, the whole engine executed 0.78% and 0.95% fewer instructions per frame.

## Emulator throughput

The comparison covers 28 game functions and two newlib routines. The rest of the v20 engine comes from the same GCC build in every image. Comparing the middle and last rows isolates this round. Comparing the first and last rows measures the cumulative difference.

| Build | 2,000 instructions/frame | 640 instructions/frame | 2,000 host FPS | 640 host FPS |
|---|---:|---:|---:|---:|
| Optimized GCC for all 30 | 389,425.70 | 540,385.22 | 95.79 (92.90–99.85) | 66.74 (60.48–68.97) |
| IR960 for 20, GCC for the next ten | 353,941.41 | 502,395.79 | 102.74 (102.28–108.85) | 68.88 (64.33–72.41) |
| IR960 for all 30 | 351,177.22 | 497,605.25 | 105.11 (102.24–107.80) | 64.98 (61.17–71.36) |

Against the build that uses GCC for the next ten, median FPS changed by **+2.31% and −5.67%** on the long and 640-frame routes, respectively. Instructions per frame changed by −0.78% and −0.95%.

Against the build that uses GCC for all 30, median FPS changed by **+9.73% and −2.64%** on the long and 640-frame routes, respectively. Instructions per frame changed by −9.82% and −7.92%.

The 30-function IR960 and GCC ranges were separate on the long replay. The 640-frame ranges overlapped substantially, with a lower median for IR960. For the ten-function comparison, the ranges overlapped on both routes. The instruction savings reproduced exactly. The FPS measurements do not show a consistent throughput gain from this batch alone.

Each FPS cell shows the median and range. The [run order](../experiments/next/measure.sh) rotates the builds over three serial trials each on the long replay. The first three 640-frame trials showed substantial variation, so the shorter comparison includes three additional trials per build in the remaining orders. All six samples per build are included. Each trial starts a fresh PyPy process. A monotonic timer runs from the end of frame eight to the final frame, covering 1,992 or 632 frames. It includes host callbacks and hashing and excludes startup, linking and initialization. These are Mac emulator FPS. Physical 80960RS speed, VM integration and display delivery require separate measurements.

## Ranking and compiler comparison

The [profile](../experiments/next/rank.py) counts each post-warm-up instruction once across the original 168- and 2,000-frame scripts. It excludes the 20 previous IR960 definitions. The ten selected functions account for 68,533,599 of 139,068,648 remaining instructions (49.28%). The [full ranking](next.json) includes 256 observed symbols. The platform callback `doom_nl_DG_DrawFrame` ranks sixth overall, with 6,232,192 instructions. It stays at GCC because it belongs to the platform display port. `P_RunThinkers` is the tenth engine function.

The original column uses the input image. The two long columns use freshly compiled, matched builds. The percentage columns measure the change from optimized GCC to IR960 for each function body, excluding callees. The 640-frame route was excluded from ranking.

| Rank | Function | Original combined instructions | Long GCC | Long IR960 | Long change | 640 change |
|---:|---|---:|---:|---:|---:|---:|
| 1 | `R_StoreWallRange` | 12,363,709 | 9,175,237 | 9,479,930 | +3.32% | +2.92% |
| 2 | `R_DrawSprite` | 9,116,639 | 6,552,914 | 6,593,596 | +0.62% | −0.24% |
| 3 | `P_MobjThinker` | 8,603,655 | 7,966,061 | 7,959,995 | −0.08% | −0.07% |
| 4 | `R_DrawPlanes` | 8,056,242 | 5,667,480 | 5,836,966 | +2.99% | +3.44% |
| 5 | `W_CacheLumpNum` | 6,909,116 | 5,726,454 | 4,184,703 | −26.92% | −26.92% |
| 6 | `Z_ChangeTag2` | 5,021,583 | 4,147,294 | 2,314,994 | −44.18% | −44.24% |
| 7 | `R_PointToAngle` | 4,744,107 | 3,684,843 | 3,800,015 | +3.13% | +2.11% |
| 8 | `R_GetColumn` | 4,733,996 | 3,692,900 | 3,496,350 | −5.32% | −5.17% |
| 9 | `SlopeDiv` | 4,667,180 | 3,870,675 | 2,064,360 | −46.67% | −46.67% |
| 10 | `P_RunThinkers` | 4,317,372 | 3,999,414 | 3,556,228 | −11.08% | −11.08% |

On the long replay, six functions improved and four regressed by this measure. `R_DrawSprite` moved slightly ahead on the other route. The largest absolute savings came from `Z_ChangeTag2`, `SlopeDiv` and `W_CacheLumpNum`. The GCC slope helper includes the leaf entry and return trampoline.

### Where the instructions went

- On the long replay the ten bodies saved 5,196,135 instructions. FTLC expanded `abs` inside `R_StoreWallRange` and `R_DrawPlanes`, while freestanding GCC called `doom_nl_abs`. That callee saved another 310,135 instructions, bringing the total to 5,506,270. The renderer rows therefore charge inline arithmetic to IR960 and leave the GCC callee cost outside the rows.
- On the 640-frame replay the same split was 2,881,971 in the selected bodies and 145,647 in the callee. All other symbols had identical instruction and entry counts between the matched builds. The [recorder](../experiments/next/record.py) checks this attribution.
- The 30-function IR960 image contains 387,424 executable bytes, down from 388,192 in the matched image and 389,632 in the GCC rebuild. The previous weak bodies remain linked.
- On the long replay the new ten added 894,142 loads relative to the matched build. `R_DrawSprite` accounted for 715,959 of those. Modeled data read misses fell from 55,735,196 to 55,499,010 against that control, but exceeded the 54,188,840 of the cumulative GCC rebuild. The modeled cache counters cannot establish hardware timing.

## Reproduce offline

Use `./run.sh --next` with the [local inputs and toolchain](top10.md#verification-and-reproduction). Docker runs with pulling and networking disabled. The new `next` subdirectory of the printed build directory contains the profiles, assembly, objects, ELF maps, logs and [receipt](next.json). Generated game binaries and WAD data stay outside Git.

1. Rebuild the previous image and its optimized GCC control, verify both object hashes and reproduce the old frame sequences and instruction totals. Rank the remaining functions before substitution.
2. [Extract](../experiments/next/prepare.py) each selected definition from a preprocessed source file with its declarations. Compile with patched GCC 3.3.6 at `-O2 -funroll-loops` and FTLC at `-O2`. FTLC receives explicit import signatures for callbacks, diagnostics and the memory copy. The [module driver](../experiments/next/lower.py) checks each IR body by digest before adapting the three array differences in `R_DrawPlanes` to i960 word arithmetic. New input versions require another layout and ABI review.
3. [Bind](../experiments/next/redirect.py) the section-relative thinker pointer to the `P_MobjThinker` symbol in both baseline copies. Link the strong definitions. Verify the resolved spawn pointer, each replacement address, execution counts, all frame hashes and repeated trial counters.
4. The extended module mode folds negative offsets and large address additions, defers one-use constants, keeps a repeated symbol address in a local register, and supports a one-argument indirect call. These changes apply to the reviewed batch. The CLI keeps its narrower contract.

## Verification

All three benchmark images matched all **3,320 visible frame hashes** across the 168-, 512-, 640- and 2,000-frame scripts. The first two scripts were used for validation only. The IR960 image used 693,957.96 and 447,592.15 instructions per frame on them. All ten functions ran on every script. All 41 compiler tests and 1,010 direct cases per image passed.

The [direct harness](../experiments/next/direct.py) checks angle octants and division boundaries, cache and tag paths, thinker callbacks and unlinking, sprite clips, sky and flat planes, and single-sided wall setup. It substitutes selected dependencies in private test memory and uses a caller frame. The replays run the linked engine. Frame checks compare the first 64 bits of SHA-256 over 64,000 visible bytes, including warm-up. These checks cover exercised paths. Hidden state and unvisited error paths remain unverified.
