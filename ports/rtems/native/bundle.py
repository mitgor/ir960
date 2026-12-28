"""Bundle validated FTLC text, never host-generated code for the test functions."""

from pathlib import Path
import re
import sys
import json
from validate import parse
from ir960 import ALU, CMP, LOAD, STORE


def export(text, name, abi):
    [body] = re.findall(
        r"^func __ftl_export\." + name + r"\(.*?^\}\n", text, re.M | re.S
    )
    parse(body, name, abi, False, {}, ALU, CMP, LOAD, STORE)
    return "static const char src_" + name + "[] = " + json.dumps(body) + ";\n"


def bundle(out, app):
    text = app.read_text()
    marker = "if(mode==6){CHECK(rtems_task_wake_after(5))"
    if text.count(marker) != 1:
        raise ValueError("unexpected RTEMS worker")
    (out / "native-app.c").write_text(
        "extern int ir960_selftest(void);\n"
        + text.replace(
            marker,
            "if(mode==6){ASSERT(ir960_selftest());CHECK(rtems_task_wake_after(5))",
        )
    )
    enc = (out / "encoder.ir").read_text()
    ir = Path("tests/kernels.ir").read_text()
    exports = dict(
        checked_page="ppi",
        column="pppiii",
        copy_page="pp",
        frame_fnv="pi",
        ready_index="i",
        ring_space="iii",
        stage_frame="ppi",
    )
    (out / "input.h").write_text(
        "".join(export(enc, f, "iiii") for f in ("ir960_mem", "ir960_reg"))
        + "".join(export(ir, k, v) for k, v in exports.items())
    )


if __name__ == "__main__":
    bundle(*(Path(x) for x in sys.argv[1:]))
