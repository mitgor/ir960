"""Lower only the reviewed next-ten bodies and extract matching GCC definitions."""

import hashlib
import json
import re
import sys
from pathlib import Path

from experiments.ftlc058.review import reviewed_digest
from experiments.next.prepare import units
from modules import Module, definition
from validate import require

abi = dict(
    zip(units.values(), ("ii", "p", "p", "", "ii", "pipi", "ii", "ii", "ii", ""))
)
imports = {
    name: ("i" * argc, "i32")
    for name, argc in dict(
        FixedMul=2,
        R_CheckPlane=3,
        R_PointToDist=2,
        R_ScaleFromGlobalAngle=1,
        ir_copy=3,
        R_PointOnSegSide=3,
        P_Random=0,
        P_SetMobjState=2,
        R_GetColumn=2,
        W_CacheLumpNum=2,
        W_LumpLength=1,
        Z_Malloc=3,
        SlopeDiv=2,
    ).items()
}
imports.update(
    {
        name: ("i" * argc, None)
        for name, argc in dict(
            R_RenderSegLoop=0,
            ir_err2=3,
            ir_err1=2,
            ir_errfile=3,
            R_DrawVisSprite=3,
            R_RenderMaskedSegRange=3,
            P_NightmareRespawn=1,
            P_XYMovement=1,
            P_ZMovement=1,
            R_MakeSpans=5,
            W_ReleaseLumpNum=1,
            ir_indirect0=1,
            W_ReadLump=2,
            Z_ChangeTag2=4,
            R_GenerateComposite=1,
            Z_Free=1,
            ir_indirect1=2,
        ).items()
    }
)


def digest(body):
    return hashlib.sha256(body.encode()).hexdigest()


def plane_offsets(body):
    # FTLC expresses exact pointer differences by shifting and multiplying
    # by a modular inverse. The pinned array extents fit signed i960 words.
    for shift, inv, size in [
        (4, -6148914691236517205, 48),
        (3, -6667497857967307813, 664),
    ]:
        pattern = rf"  (%\d+):i64 = Sar (%\d+), {shift}\n  (%\d+):i64 = Mul \1, {inv}\n"
        body, count = re.subn(pattern, rf"  \3:i32 = SDiv \2, {size}\n", body)
        require(count == 1, "unexpected pointer difference")
    require(body.count("%42:i64 = Sar %41, 1") == 1, "unexpected opening stride")
    return body.replace("%42:i64 = Sar %41, 1", "%42:i32 = Sar %41, 1")


def rename(asm):
    for old, new in (
        ("abs", "doom_nl_abs"),
        ("memcpy", "doom_nl_memcpy"),
        ("ir_copy", "doom_nl_memcpy"),
        ("ir_err1", "I_Error"),
        ("ir_err2", "I_Error"),
        ("ir_errfile", "I_Error"),
    ):
        asm = re.sub(r"\b_" + old + r"\b", "_" + new, asm)
    return asm


def gcc_body(gcc, name):
    body = gcc.split("\t.globl _" + name + "\n")[1]
    body = re.split(
        r"^(?:\s*\.align 4$|\s*\.(?:bss|comm|globl)|\s*\.data$)", body, flags=re.M
    )[0]
    if name == "SlopeDiv":
        # Preserve the leaf entry and return trampoline. Localize its
        # inner label so the profiler charges both entries to SlopeDiv.
        body = gcc[gcc.index("_SlopeDiv:\n") :]
        body = body.replace("SlopeDiv.lf", "L9960")
    for label in sorted(set(re.findall(r"\bLC\d+\b", body))):
        (literal,) = re.findall("^" + label + r":\n(?:\s*\.ascii .*\n)+", gcc, re.M)
        body += literal
    require("_" + name + ":" in body, name)
    return ".text\n.align 4\n.globl _" + name + "\n" + rename(body) + "\n"


if __name__ == "__main__":
    out = Path(sys.argv[1])
    reviewed = json.loads(Path(__file__).with_name("reviewed.json").read_text())
    for unit, name in units.items():
        text = definition((out / (unit + ".ir")).read_text(), name)
        reviewed_digest(name, text, reviewed[name])
        if name == "R_DrawPlanes":
            text = plane_offsets(text)
        (out / (name + ".gcc.s")).write_text(
            gcc_body((out / (unit + ".gcc.s")).read_text(), name)
        )
        asm = Module(extended=True).compile(
            text, name, abi[name], digest(text), imports, {}
        )
        (out / (name + ".ir.s")).write_text(".text\n" + rename(asm) + "\n")
