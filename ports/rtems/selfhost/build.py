"""Embed the exact unpreprocessed sources used in the RTEMS bootstrap."""

import json
from pathlib import Path
import sys

HERE = Path(__file__).parent


def source(registers=False):
    code = (HERE.parent / "native/encode.c").read_text() + (
        HERE / "compiler.c"
    ).read_text()

    if registers:
        code = code.replace("unsigned ir960_compile_c(", "unsigned ir960_stack(")
        code += (HERE / "registers/allocate.c").read_text()
    return code


def build(out, app, registers=False):
    code = source(registers)
    sample = (HERE / "sample.c").read_text()
    if max(len(code), len(sample)) >= 21949 or not (code + sample).isascii():
        raise ValueError("input exceeds compiler arena")
    (out / "seed.c").write_text(code)
    (out / "sources.h").write_text(
        "static const char compiler_source[] = " + json.dumps(code) + ";\n"
        "static const char sample_source[] = " + json.dumps(sample) + ";\n"
    )
    (out / "app.c").write_text(worker_app(app, "ir960_bootstrap"))


def worker_app(app, entry):
    """Raise the worker stack and run the test before the five-tick sleep."""
    text = app.read_text()
    edits = {
        "workspace[32768]": "workspace[98304]",
        "0x574f5230+i,2,4096,": "0x574f5230+i,2,65536,",
        "if(mode==6){CHECK(rtems_task_wake_after(5))": f"if(mode==6){{ASSERT({entry}());CHECK(rtems_task_wake_after(5))",
    }
    for old, new in edits.items():
        if text.count(old) != 1:
            raise ValueError(old)
        text = text.replace(old, new)
    return f"extern int {entry}(void);\n" + text


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:] == ["--registers"])
