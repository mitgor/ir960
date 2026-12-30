import json
import re
import sys
from pathlib import Path

from experiments.ftlc058.review import reviewed_digest
from experiments.ten.prepare import units
from modules import Module, definition

manifest = Path(__file__).with_name("reviewed.json")
imports = {
    n: ("i" * a, ty)
    for n, a, ty in [
        ("ir_indirect0", 1, None),
        ("ir_indirect3", 4, "i32"),
        ("ir_error3", 4, None),
        ("ir_error6", 7, None),
        ("ir_diag", 3, "i32"),
        ("doom_span", 7, None),
        ("doom_column_c", 1, None),
        ("FixedMul", 2, "i32"),
        ("V_MarkRect", 4, None),
        ("AM_drawMline", 2, None),
        ("R_GetColumn", 2, "i32"),
        ("R_MapPlane", 3, None),
    ]
}
symbols = {"plr": "_ir_am_plr", "_impure_ptr": "_doom_nl__impure_ptr"}


def rename(asm):
    for old, new in (
        ("_ir_error3", "_I_Error"),
        ("_ir_error6", "_I_Error"),
        ("_ir_diag", "_doom_nl_fprintf"),
        ("_fprintf", "_doom_nl_fprintf"),
        ("__impure_ptr", "_doom_nl__impure_ptr"),
        ("_plr", "_ir_am_plr"),
    ):
        asm = re.sub(r"\b" + old + r"\b", new, asm)
    return asm


reviewed = json.loads(manifest.read_text())


def generate(out, dest, mode, jt=False):
    for u, names in units.items():
        text = (out / (u + ".ir")).read_text()
        gcc = (out / (u + ".gcc.s")).read_text()
        for name in names:
            body = definition(text, name)
            abi, original = reviewed[name]
            digest = reviewed_digest(name, body, original)
            tune = (mode in ("--tune", "--three")) and name in (
                "R_RenderSegLoop",
                "AM_drawFline",
            )
            compact = mode == "--three" and name in (
                "AM_clipMline",
                "R_DrawSpanLow",
                "R_MapPlane",
            )
            # Reviewed scalar definitions have separate storage in the v20 image.
            words = ("_ds_x1", "_ds_x2", "_ds_y") if name == "R_DrawSpanLow" else ()
            asm = Module(
                tune=tune, compact=compact, distinct_words=words, jt=jt
            ).compile(body, name, abi, digest, imports, symbols)
            (dest / (name + ".ir.s")).write_text(".text\n" + rename(asm) + "\n")
            # Extract the selected GCC definition and any referenced diagnostics.
            body = gcc.split("\t.globl _" + name + "\n")[1]
            body = re.split(
                r"^(?:\s*\.align 4$|\s*\.(?:bss|comm|globl)|\s*\.data$)",
                body,
                flags=re.M,
            )[0]
            for label in sorted(set(re.findall(r"\bLC\d+\b", body))):
                (literal,) = re.findall(
                    "^" + label + r":\n(?:\s*\.ascii .*\n)+", gcc, re.M
                )
                body += literal
            (dest / (name + ".gcc.s")).write_text(
                ".text\n.align 4\n.globl _" + name + "\n" + rename(body) + "\n"
            )


if __name__ == "__main__":
    out = Path(sys.argv[1])
    generate(out, out, sys.argv[2] if len(sys.argv) > 2 else "")
