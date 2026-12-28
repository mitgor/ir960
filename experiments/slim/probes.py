"""Linked private paths with the small lighting bank and run-length dispatch."""

import struct
from itertools import product
from experiments.fast.probes import masked
from experiments.median.probes import AREA, BASE, LIGHT, setup


def extra_cases(old, new):
    images = [setup(old), setup(new)]
    images[1].word("ir_wall_live", LIGHT)
    checks = {"fused_posts": masked(images)}
    # Hit endpoints on both sides of the 32-pixel block limit and compare
    # clipping and scratch output on columns with multiple separate posts.
    total = 0
    for step, length, start in product(
        (1, 2047, 2048, 2049, 11264, 11265, 65536),
        (1, 12, 31, 32, 33, 65, 112),
        (-3, 0, 9),
    ):
        state = []
        for p in images:
            p.word("dc_texturemid", (84 - start) * 65536)
            p.word("sprtopscreen", start * 65536)
            p.word("dc_iscale", step)
            p.mem[BASE : BASE + 2] = bytes([0, length])
            p.mem[BASE + length + 4 : BASE + length + 6] = bytes([length + 3, 39])
            p.mem[BASE + length + 47] = 255
            struct.pack_into("<h", p.mem, BASE + 5120 + 98, 168)
            struct.pack_into("<h", p.mem, BASE + 6144 + 98, -1)
            p.mem[AREA] = bytes([193]) * 64032
            p.call("R_DrawMaskedColumn", BASE)
            state.append(
                (
                    p.mem[AREA],
                    *[
                        p.get(k)
                        for k in (
                            "dc_source",
                            "dc_yl",
                            "dc_yh",
                            "dc_texturemid",
                            "dc_postlength",
                        )
                    ],
                )
            )
        assert state[0] == state[1], (step, length, start)
        total += 1
    checks["multi_post"] = total
    return checks
