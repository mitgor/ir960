"""One definition per unit. Preserve the target's declarations and global bindings."""

import re
import sys
from pathlib import Path

units = dict(
    r_segs="R_StoreWallRange",
    r_things="R_DrawSprite",
    p_mobj="P_MobjThinker",
    r_plane="R_DrawPlanes",
    w_wad="W_CacheLumpNum",
    z_zone="Z_ChangeTag2",
    r_main="R_PointToAngle",
    r_data="R_GetColumn",
    tables="SlopeDiv",
    p_tick="P_RunThinkers",
)
header = """extern void ir_indirect0(void (*f)(void));
extern void ir_indirect1(void *f,void *arg);
extern void ir_err1(const char*,int);
extern void ir_err2(const char*,int,int);
extern void ir_errfile(const char*,const char*,int);
extern void *ir_copy(void*,const void*,unsigned);
"""
if __name__ == "__main__":
    out = Path(sys.argv[1])
    for u, name in units.items():
        text = (out / (u + ".c")).read_text()
        (m,) = re.finditer(r"\b" + name + r"\s*\([^;{}]*?\)\s*\n\{\n", text)
        end = text.index("\n}", m.end()) + 2
        before = text[: m.start()]
        before = re.sub(r"\)\s*\n\{\n.*?^\}", ");", before, flags=re.S | re.M)
        body = text[m.start() : end] + "\n"
        (out / (u + ".gcc.c")).write_text(before + body)
        body = body.replace("colfunc ();", "ir_indirect0(colfunc);").replace(
            "currentthinker->function.acp1 (currentthinker);",
            "ir_indirect1((void*)currentthinker->function.acp1,currentthinker);",
        )
        body = re.sub(
            r"\bI_Error\s*\(",
            {"r_segs": "ir_err2(", "z_zone": "ir_errfile("}.get(u, "ir_err1("),
            body,
        )
        body = re.sub(r"\bmemcpy\s*\(", "ir_copy(", body)
        (out / (u + ".ftlc.c")).write_text(header + before + body)
    (out / "next-targets").write_text("\n".join(units.values()) + "\n")
