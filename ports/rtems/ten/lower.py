"""Reviewed i960 RTEMS 4.6.6 SSA definitions only."""

from pathlib import Path
import hashlib
import sys
import json
import re
from ports.rtems.ten.loops import specialize
from modules import Module, definition
from ports.rtems.ten.prepare import units

imports = {
    "_Internal_error_Occurred": ("iii", None),
    "_Heap_Initialize": ("iiii", "i32"),
    "_Heap_Allocate": ("ii", "i32"),
    "_Workspace_Allocate_or_fatal_error": ("i", "i32"),
    "_Objects_Initialize_information": ("iiiiiii", None),
    "_Thread_Load_environment": ("i", None),
    "_Thread_Ready": ("i", None),
    "_User_extensions_Thread_start": ("i", None),
    "memset": ("iii", "i32"),
}


class Kernel(Module):
    tables = ({**Module.tables[0], "URem": "remo"}, *Module.tables[1:])


def lower(body, name, abi, digest):
    if hashlib.sha256(body.encode()).hexdigest() != digest:
        raise ValueError(f"unreviewed IR for {name}")
    body = re.sub(r"= Not (%\d+)", r"= Xor \1, -1", body)
    body = re.sub(r"%\d+:i64 = Syscall.volatile_write4 0, ", "Store.i32 ", body)
    return Kernel(extended=True).compile(
        body, name, abi, hashlib.sha256(body.encode()).hexdigest(), imports, {}
    )


def generate(out):
    manifest = json.loads(Path(__file__).with_name("reviewed.json").read_text())
    for unit, names in units.items():
        text = (out / (unit + ".ir")).read_text()
        asm = [".text"]
        for name in names:
            body = definition(text, name)
            asm.append(specialize(name, lower(body, name, *manifest[name])))
        (out / (unit + ".ir.s")).write_text("\n".join(asm) + "\n")


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
