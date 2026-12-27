"""Preserve module boundaries and make the audited i960 calls explicit for FTLC."""

import re
import sys
from pathlib import Path

units = {
    "am_map": ["AM_clipMline", "AM_drawFline", "AM_drawWalls"],
    "r_draw": ["R_DrawColumnLow", "R_DrawSpanLow"],
    "r_plane": ["R_MapPlane", "R_MakeSpans"],
    "r_things": ["R_DrawMaskedColumn"],
    "r_segs": ["R_RenderSegLoop"],
    "v_video": ["V_DrawPatch"],
}
names = sum(units.values(), [])


def replace_body(text, pattern):
    m = re.search(pattern + r"\s*\([^)]*\)\s*\{", text)
    assert m, pattern
    depth = 1
    for i in range(m.end(), len(text)):
        depth += (text[i] == "{") - (text[i] == "}")
        if not depth:
            return (
                text[: m.start()]
                + m[0].removeprefix("static ").rstrip("{").strip()
                + ";"
                + text[i + 1 :]
            )
    raise ValueError(pattern)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    for unit in units:
        s = (out / (unit + ".c")).read_text()
        if unit == "r_draw":
            s = replace_body(s, r"static void doom_span")
        if unit == "v_video":
            s = replace_body(s, r"void V_MarkRect")
        (out / (unit + ".gcc.c")).write_text(s)
        # Keep callbacks opaque through FTLC's whole-program analysis. The
        # backend turns each intrinsic into callx through its first operand.
        header = """extern void ir_indirect0(void (*f)(void));
extern int ir_indirect3(void *f,void *p,int x,int y);
extern int ir_diag(void*,const char*,int);
extern void ir_error3(const char*,int,int,int);
extern void ir_error6(const char*,int,int,int,int,int,int);
"""
        s = re.sub(r"\b(colfunc|spanfunc)\s*\(\s*\);", r"ir_indirect0(\1);", s)
        s = s.replace(
            "!patchclip_callback(patch, x, y)",
            "!ir_indirect3((void*)patchclip_callback,patch,x,y)",
        )
        s = s.replace(
            "fprintf((_impure_ptr->_stderr),", "ir_diag((_impure_ptr->_stderr),"
        )
        for prompt in (
            "R_DrawColumn:",
            "R_DrawSpan:",
            "R_MapPlane:",
            "Bad V_DrawPatch x=",
        ):
            s = re.sub(
                r'I_Error\s*\(\s*"' + re.escape(prompt),
                ("ir_error6" if prompt.startswith("Bad") else "ir_error3")
                + '("'
                + prompt,
                s,
            )
        (out / (unit + ".ftlc.c")).write_text(header + s)
