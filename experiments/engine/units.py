"""Build freestanding translation units from the pinned local game tree."""

import hashlib
import json
import re
import sys
from pathlib import Path

out, src, lib = map(Path, sys.argv[1:4])
inputs = {}


def read(path):
    data = path.read_bytes()
    inputs[path.name] = hashlib.sha256(data).hexdigest()
    return data.decode()


def definition(text, name):
    return re.search(
        r"(?m)^(?:int|fixed_t|void)\s+" + name + r"\s*\([^)]*\)\s*\{[^\n]*\n.*?^\}",
        text,
        re.S,
    )[0]


def emit(name, data):
    (out / (name + ".c")).write_text(data + "\n")


fixed = read(src / "m_fixed.h")
emit(
    "FixedMul",
    "typedef long long int64_t;\n"
    + fixed
    + "\n"
    + definition(read(src / "m_fixed.c"), "FixedMul"),
)
emit(
    "doom_span", read(src / "span.h").replace("static void doom_span", "void doom_span")
)
emit(
    "doom_screen_copy",
    read(src / "screen_copy.h").replace(
        "static void doom_screen_copy", "void doom_screen_copy"
    ),
)
bounds = read(src / "m_bbox.h")
emit(
    "boxes",
    fixed
    + "\n#define INT_MIN (-2147483647-1)\n#define INT_MAX 2147483647\n"
    + bounds[bounds.index("enum") : bounds.index("};") + 2]
    + "\n"
    + read(src / "m_bbox.c").split('#include "m_bbox.h"')[1],
)
emit(
    "P_AproxDistance",
    fixed
    + "\n#ifdef __i960__\n#define abs __builtin_abs\n#else\n#include <stdlib.h>\n#endif\n"
    + definition(read(src / "p_maputl.c"), "P_AproxDistance"),
)
defs = read(src / "r_defs.h")
node = defs[: defs.index("} node_t;")]
node = node[node.rindex("typedef struct") :] + "} node_t;"
emit(
    "R_PointOnSide",
    fixed
    + "\n"
    + node
    + """
#ifdef __wasm__
extern __attribute__((import_module("env"),import_name("FixedMul"))) int FixedMul(int,int);
#endif
"""
    + definition(read(src / "r_point_side.c"), "R_PointOnSide"),
)
for name, args in [
    ("memset", "void *m, int c, unsigned n"),
    ("memcpy", "void *dst0, const void *src0, unsigned len0"),
]:
    code = read(lib / (name + ".c"))
    body = code.split(
        "#if defined(PREFER_SIZE_OVER_SPEED) || defined(__OPTIMIZE_SIZE__)"
    )[1].split("#else")[0]
    emit(
        "doom_nl_" + name,
        "void *doom_nl_"
        + name
        + "("
        + args
        + ") {"
        + body.replace("_PTR", "void *")
        + "}",
    )
column = Path(sys.argv[4])
emit("doom_column_c", read(column / "column.c").split("#ifndef __i960__")[0])
(out / "column.h").write_text(read(column / "column.h"))
(out / "inputs.json").write_text(json.dumps(inputs, indent=2) + "\n")
