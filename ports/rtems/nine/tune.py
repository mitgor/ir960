"""Opt-in late rewrites on the exact assembly produced by the RTEMS port."""

import hashlib
import json
from pathlib import Path
import sys
from modules import definition
from ports.rtems.ten.lower import lower, units
from ports.rtems.ten.loops import specialize, change

HERE = Path(__file__).parent
DIGESTS = json.loads((HERE / "inputs.json").read_text())


def tune(name, s):
    if name == "_Workspace_Handler_initialization":
        return s
    if hashlib.sha256(s.encode()).hexdigest() != DIGESTS.get(name):
        raise ValueError(f"unreviewed assembly for {name}")

    if name == "_Workspace_Allocate_or_fatal_error":
        # The error handler does not return. Keep the allocation result in g0.
        return s.replace("mov g0,r4\ncmpobne 0,r4,", "cmpobne 0,g0,").replace(
            "mov r4,g0\nret", "ret"
        )

    if name == "_Objects_Handler_initialization":
        # Only the fatal path calls out. The success path can keep its arguments.
        return s.replace("movl g0,r4\n", "").replace("r4", "g0").replace("r5", "g1")

    if name == "_Thread_Start":
        # Inspect the state in a scratch register and forward the original g0.
        return s.replace("ld 16(r4),g0\nbbs 0,g0,", "ld 16(r4),g5\nbbs 0,g5,").replace(
            "mov r4,g0\ncallx __Thread_Load_environment",
            "callx __Thread_Load_environment",
        )

    if name == "_Thread_Set_priority":
        # Fold scaled addresses into MEMB and turn XOR -1 into NOT.
        return (
            s.replace("ldconst 0xffffffff,r10\n", "")
            .replace("shlo 4,g1,g3\naddo g3,g2,g2", "lda (g2)[g1*16],g2")
            .replace(
                "shlo 2,g3,g3\nlda __Priority_Bit_map,r14\naddo g3,r14,g3",
                "lda __Priority_Bit_map[g3*4],g3",
            )
            .replace("xor r10,", "not ")
        )

    if name == "_Heap_Initialize":
        # Reuse the dummy flag, clear the busy bit without a literal, and
        # address the final sentinel via its already computed pointer.
        return (
            s.replace("mov 1,r12", "mov 1,g5")
            .replace("st r12,(g1)", "st g5,(g1)")
            .replace("ldconst 0xfffffffe,r14\nand r14,g2,g3", "andnot 1,g2,g3")
            .replace(
                "st g2,(g1)[g3*1]\nmov 1,g5\nst r12,4(g1)[g3*1]",
                "st g2,(g4)\nst g5,4(g4)",
            )
            .replace(
                "cmpobe 0,g4,L_Heap_Initialize_b3\nL_Heap_Initialize_b2:\nb L_Heap_Initialize_b5",
                "cmpobne 0,g4,L_Heap_Initialize_b5",
            )
            .replace(
                "cmpobe 0,g3,L_Heap_Initialize_b2", "cmpobe 0,g3,L_Heap_Initialize_b5"
            )
        )

    if name == "_Heap_Allocate":
        # Keep page_size live across the search. Block list writes cannot
        # overlap this field in a valid heap. Make the split path fall through.
        s = (
            s.replace("ldconst 0xfffffffe,r11\n", "")
            .replace("and r11,", "andnot 1,")
            .replace(
                "ld 20(g0),g2\nremo g2,g1,g4\naddo g2,g1,g1\naddo 8,g1,g3\nsubo g4,g2,g1\ncmpobe 0,g4,L_Heap_Allocate_select154",
                "ld 20(g0),g7\nremo g7,g1,g4\naddo 8,g7,g2\naddo g2,g1,g3\ncmpobe 0,g4,L_Heap_Allocate_select154\nsubo g4,g7,g1",
            )
            .replace("ld 20(g0),g0\nsubo 1,g0,g1", "subo 1,g7,g1")
            .replace(
                "subo g1,g0,g0\naddo g0,g2,g1\nst g0,-4(g2)[g0*1]\nmov g1,g0",
                "subo g1,g7,g1\naddo g1,g2,g0\nst g1,-4(g0)",
            )
            .replace("st g5,(g1)[g2*1]", "st g5,(g4)")
            .replace("st g5,4(g1)[g2*1]", "st g5,4(g4)")
            .replace("L_Heap_Allocate_b10", "L_Heap_Allocate_b9")
        )
        prefix, rest = s.split("addo 8,g2,g2\ncmpobg g5,g2,L_Heap_Allocate_b7\n")
        whole, rest = rest.split("L_Heap_Allocate_b8:")
        finish, split = rest.split("L_Heap_Allocate_b7:\n")
        finish = finish.split("L_Heap_Allocate_b9:")[0]
        return (
            prefix
            + "cmpoble g5,g2,L_Heap_Allocate_b6\n"
            + split.split("b L_Heap_Allocate_b8")[0]
            + "L_Heap_Allocate_b8:"
            + finish
            + "L_Heap_Allocate_b9:\nmov 0,g0\nret\n"
            + whole
            + "b L_Heap_Allocate_b8"
        )

    if name == "_Thread_queue_Initialize":
        # Share the first sentinel for both supported disciplines. Leave
        # queues untouched for unknown values. Keep one zero across stores.
        s = change(
            s,
            "cmpobe 0,g1,",
            "L_Thread_queue_Initialize_b2:",
            "cmpobl 1,g1,L_Thread_queue_Initialize_b4\nmov g1,g3\n",
        )
        s = s.split("L_Thread_queue_Initialize_b3:")[0]
        return (
            s.replace("mov 0,r12\n", "")
            .replace("st r12,64", "mov 0,r12\nst r12,64")
            .replace(
                "st g0,8(g0)", "st g0,8(g0)\ncmpobe 0,g3,L_Thread_queue_Initialize_b4"
            )
        )

    if name == "_Watchdog_Handler_initialization":
        # Both global Chain_Control instances are 16-byte aligned. Store
        # exactly the three live words, preserving the fourth padding word.
        s = s.replace("mov 0,r12\n", "").replace("st r12,", "st g5,")
        s = s.replace("lda __Watchdog_Ticks_chain,r3", "mov 0,g5")
        s = s.split("addo 4,r3,g0")[0]
        for clock in ("Ticks", "Seconds"):
            s += f"lda __Watchdog_{clock}_chain,g6\naddo 4,g6,g4\nstt g4,(g6)\n"
        return s + "ret"

    if name == "_Thread_Handler_initialization":
        # In a word-aligned, 16-byte-stride header array the offset-4 pair
        # is aligned iff bit 2 of the base is set. Keep a scalar fallback.
        s = s.replace("mov 0,r12\nst r12,", "st r12,").replace(
            "st r12,__Context", "mov 0,r12\nst r12,__Context"
        )
        return change(
            s,
            "mov 0,g3\nLready:",
            "L_Thread_Handler_initialization_b4:",
            """mov 0,g4
bbc 2,g0,Lscalar
mov g0,g5
Lpair:
addo 4,g5,g1
st g1,(g5)
stl g4,4(g5)
addo 16,g5,g5
addo 4,g5,g1
st g1,(g5)
stl g4,4(g5)
addo 16,g5,g5
cmpobne g2,g5,Lpair
b L_Thread_Handler_initialization_b4
Lscalar:
addo 4,g0,g1
st g1,(g0)
st g4,4(g0)
st g0,8(g0)
addo 16,g0,g0
cmpobne g2,g0,Lscalar
""",
        )
    raise ValueError(name)


def generate(src, dest):
    manifest = json.loads((HERE.parent / "ten/reviewed.json").read_text())
    for unit, names in units.items():
        text = (src / (unit + ".ir")).read_text()
        asm = [".text"]
        for name in names:
            body = definition(text, name)
            previous = specialize(name, lower(body, name, *manifest[name]))
            asm.append(tune(name, previous))
        (dest / (unit + ".s")).write_text("\n".join(asm) + "\n")


if __name__ == "__main__":
    generate(Path(sys.argv[1]), Path(sys.argv[2]))
