# Optimization history

[Documentation](README.md) · [Benchmark guide](benchmarks.md) · [Open work](../ROADMAP.md)

## Backend milestones

- [FTLC 0.5.8 port](../results/ftlc058.md) extends unsigned interval coverage and checks compiler output against the previous pin.

- [Native RTEMS card tests](../results/card055.md) compare IR960 and unrolled GCC on the AcceleRAID 160.

- [FTLC 0.5.5 port](../results/ftlc055.md) adds six compiler and validation changes while preserving the previous benchmark code.

- [Shared-table Doom data placement](../results/jt-offset.md) reduced data misses on both routes with identical instruction counts. The long route lost 0.77% median FPS, so the existing layout stays preferred. Includes process CPU and elapsed timings.
- [Doom cache placement](../results/jt-balance.md) reduced both kinds of cache misses on three scripts. The shared-table renderer stays preferred because the candidate lost median FPS.
- [Shared Doom span table](../results/jt-wide.md) reduced instruction misses on both routes while keeping complete-frame medians under 300,000 and passing the median FPS check. Data misses rose slightly.
- [Doom instruction-cache trials](../results/jt-icache.md) restored the earlier miss rates in three experimental builds. All three lost emulator FPS, so the previous renderer remains preferred.
- [Six more JT optimizations](../results/jt-next.md) bring both Doom medians below 300,000 instructions. Includes the FPS acceptance rule, rejected variants, cache tradeoffs and the gzip and RTEMS comparisons.
- [Compact Doom renderer](../results/jt-compact.md) fixes the instruction-cache regression on both routes and measures complete 3D frames against two IR960 builds and unrolled GCC -O3.

- [300k Doom trial and compact gzip](../results/jt-sprint.md) measures six experimental renderer changes and private codec optimizations against the 0.5.3 port and optimized GCC.
- [FTLC 0.5.3 port](../results/ftlc053.md) covers scalar folding, branch lowering and the matched Doom, gzip and RTEMS comparison.

- [Data-cache optimization](../results/jt-data.md) adds two compiler loop transformations and an optional trace-based data placement step. It records both Doom routes against three GCC configurations.
- [Automatic JT placement](../results/jt-auto.md) chooses link order from twelve short-route views and checks the result on both routes.
- [JT cost and cache study](../results/jt-cost.md) evaluates aligned fills, packed decoding and renderer placement. See the [Apple Silicon assessment](apple-silicon.md) for the separate FTLC branch and native M4 Max results.
- [JT follow-up](../results/jt-replay.md) covers shared indexing, the reviewed gzip fast paths and two Doom routes. It separates general compiler changes from workload-specific optimizations.
- [JT speed mode](../results/jt.md) adds opt-in address, scheduling, selection, layout and allocation policies to the standalone compiler. The comparison covers all seven kernels and the shared gzip module.

The [prototype](../results.json) established seven scalar exports and a baseline assembly hash. Address folding used displacement and scaled modes. Ring arithmetic and ready-bit lookup gained most on synthetic tests. FNV alone remained two instructions behind unrolled GCC over 64,768 bytes.

- [Validation](../validate.py) added signature, width, control-flow and dominance checks. [Negative tests](../tests/test_rejection.py) protect the distinction between ordinary volatile words and atomics.
- [Frontend changes](../volatile.patch) added unroll controls and explicit access tags. The adaptive policy reduced staging with FNV from 388,621 to 291,469 instructions. The seven-function span grew from 880 to 1,296 bytes. [Current kernel data](../results/current.json)
- [Register allocation](../ir960.py) preserves live values across direct calls, stages cyclic moves and folds address arithmetic. The [stack fallback](../spill.py) handles register pressure. The optional scheduler changes instruction order without reducing the measured count.
- [Mixed builds](../results/README.md) tested interoperability with GCC in both directions. The original runner retained the handoff protocol. Replacing two page helpers reduced one unchecked callback by 37.14%. The separate single-column substitution saved about 2% over the full replay.

## All studies in order

Append the first column to `./run.sh`. A report gives the rationale, exact changes, controls and limits. Source links lead to the relevant driver or transformation. JSON contains the measurements. Later switches rebuild their prerequisites.

| Switch and report | What changed | Implementation | Data |
|---|---|---|---|
| [`--study`](../results/README.md) | Compare unrolling and scheduling, test volatile access order, nested calls, spills and FIFO code, then link RAM1 helpers and one Doom column. | [Code](../experiments/study.sh) | [JSON](../results/study.json) |
| [`--engine`](../results/engine.md) | Lower fixed-point arithmetic and paired copies. Compare eight game functions and isolate two newlib replacements. | [Code](../experiments/engine/lower.sh) | [JSON](../results/engine.json) |
| [`--top10`](../results/top10.md) | Profile remaining GCC code. Bind globals and callbacks, support halfwords, fixed stack objects, selected division and tail calls. Reach 20 substitutions. | [Code](../experiments/ten/lower.py) | [JSON](../results/top10.json) |
| [`--tune`](../results/tune.md) | Reduce indexed address work and conditional updates in automap lines and the wall segment loop. Check the choice on a separate route. | [Code](../modules.py) | [JSON](../results/tune.json) |
| [`--three`](../results/three.md) | Tune line clipping, low-detail spans and plane mapping. Forward checked words and reduce argument traffic. | [Code](../experiments/ten/lower.py) | [JSON](../results/three.json) |
| [`--next`](../results/next.md) | Profile again and compile ten more functions. Measure their incremental cost within the 30-function image. | [Code](../experiments/next/lower.py) | [JSON](../results/next.json) |
| [`--four`](../results/four.md) | Reuse sprite bounds and wall setup, unroll plane traversal and move the zero-vector test in the angle routine. | [Code](../experiments/four/lower.py) | [JSON](../results/four.json) |
| [`--six`](../results/six.md) | Shift column coordinates, align wide fills, unroll spans and screen copies, retain wall state and conditionally repair signed products. | [Code](../experiments/six/lower.py) | [JSON](../results/six.json) |
| [`--cross`](../results/cross.md) | Keep automap state in registers, combine span bits, pass column arguments directly, inline fixed multiplies, batch patch pixels and widen copies. | [Code](../experiments/cross/lower.py) | [JSON](../results/cross.json) |
| [`--pairs`](../results/pairs.md) | Store paired pixels, reuse repeated texels, check post endpoints, pass packed coordinates, specialize short copies and cache automap walls. | [Code](../experiments/pairs/lower.py) | [JSON](../results/pairs.json) |
| [`--views`](../results/views.md) | Reuse wall state, skip unchanged edges, share sprite clipping, index columns by scale, inline slope division and reuse composite textures. | [Code](../experiments/views/lower.py) | [JSON](../results/views.json) |
| [`--frames`](../results/frames.md) | Reuse shaded texels, widen column and span loops, batch aligned copies, retain textured wall state and cache eligible opaque backgrounds. | [Code](../experiments/frames/lower.py) | [JSON](../results/frames.json) |
| [`--median`](../results/median.md) | Fuse span edges into plane drawing, keep plane state live, simplify products, hoist palette addressing and accelerate resident lumps and opaque columns. | [Code](../experiments/median/lower.py) | [JSON](../results/median.json) |
| [`--fast`](../results/fast.md) | Pre-shade flats, shorten packed indices, specialize solid walls, cache projection increments, index sprite visibility and fuse masked setup. | [Code](../experiments/fast/lower.py) | [JSON](../results/fast.json) |
| [`--lean`](../results/lean.md) | Keep unshaded flats contiguous, pre-shade walls, select loops by scale and segment, reuse projection data and separate conflicting code. | [Code](../experiments/lean/lower.py) | [JSON](../results/lean.json) |
| [`--slim`](../results/slim.md) | Reduce cache banks, compress lighting metadata, extend texel runs, simplify plane setup, fuse post sampling and batch writes with revised placement. | [Code](../experiments/slim/lower.py) | [JSON](../results/slim.json) |
| [`--swift`](../results/swift.md) | Profile lighting demand, skip absent wall work, specialize plane spans, inline short posts and patches, tune clears and placement, and fast-path stationary actors. | [Code](../experiments/swift/lower.py) | [JSON](../results/swift.json) |

## Compare the same metric

The [paired-pixel build](../results/pairs.md) reached a mean of 198,720 instructions on the long route including automap frames. Its compiler-only run measured 216,698. The [views study](../results/views.md) then isolated the renderer and the [frames study](../results/frames.md) counted the rest of the 3D frame. Later rounds target the **median complete 3D frame**.

| Build | Long median | Short median | Main tradeoff |
|---|---:|---:|---|
| [median](../results/median.md) | 397,795.5 | 392,057 | More specialized low-detail paths |
| [fast](../results/fast.md) | 368,100.5 | 364,470 | Additional cache storage |
| [lean](../results/lean.md) | 349,044.5 | 339,746 | Fewer total misses, higher write misses and memory use |
| [slim](../results/slim.md) | 339,483 | 333,566 | Linked footprint down 14.48% |
| [swift](../results/swift.md) | 324,697 | 316,142 | Linked footprint down another 3.23%, instruction misses up |

## What transfers to other programs

Use the [scalar interface](compiler.md) for fresh inputs. The [module patch](../experiments/ten/module.patch) and [module compiler](../modules.py) extend that interface for audited translation units. Later passes such as [swift](../experiments/swift/reviewed.json) require exact generated assembly and known layouts. A cached background, immutable palette or precomputed lighting policy depends on engine state. Recheck invariants and test unseen routes before applying those changes elsewhere.
