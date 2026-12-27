"""Extra passes for four exact, reviewed renderer bodies only."""

import json
import re
import sys
from pathlib import Path

from experiments.next.lower import abi, digest, imports, plane_offsets, rename
from experiments.next.prepare import units
from modules import Module, definition
from validate import require

reviewed = json.loads(Path(__file__).with_name("reviewed.json").read_text())
targets = tuple(reviewed["ir"])


def sink_zero_test(body):
    # Only the octant 0 <= dx <= dy can contain the origin. There dy == 0
    # implies dx == 0. No absolute value or negation on this path.
    body = body.replace("  %9:i32 = Eq %4, 0\n  CondBr %9, b9, b1", "  Br b1")
    start, end = body.index("b9:"), body.index("b10:")
    check = (
        body[start:end].replace("preds b0", "preds b14").replace("b17, b10", "b17, b15")
    )
    body = (body[:start] + body[end:]).replace("preds b1 b9", "preds b1")
    return body.replace(
        "b16, b15\nb15:  ; preds b14", "b16, b9\n" + check + "b15:  ; preds b9"
    )


def reuse_fields(body, start, end, addresses):
    """The first load of each reviewed address dominates all its reloads."""
    a = body.index(start)
    b = body.index(end, a)
    values = {}

    def load(m):
        dst, op, addr = m.groups()
        if addr not in addresses:
            return m[0]
        if addr not in values:
            values[addr] = (op, dst)
            return m[0]
        kind, src = values[addr]
        require(kind == op, m[0])
        # These are all target words, including sign-extended indices.
        return m[0].split(" = ")[0] + " = Copy " + src

    region = re.sub(
        r"^  (%\d+):i(?:32|64) = (Load\.s?i32!t\d+) (%\d+)$",
        load,
        body[a:b],
        flags=re.M,
    )
    require(set(values) == addresses, start)
    return body[:a] + region + body[b:]


def wall(body):
    # No calls in b7..b49. Writes through drawseg_t and to other named
    # globals cannot change ds_p, frontsector, viewz or backsector.
    body = reuse_fields(body, "b7:", "b50:", {"%12", "%228", "%233", "%261"})
    body = reuse_fields(body, "b62:", "b67:", {"%233"})
    body = reuse_fields(body, "b84:", "b91:", {"%247"})
    return body.replace("%49:i64 = Load.i32!t6 %46", "%49:i64 = Copy %45")


def store_literals(asm):
    # The backend reserves r3 for relocation caching and r13 for call
    # scratch. Check both are free, including implicit register pairs.
    require(
        not re.search(r"\br(?:3|13)\b|^(?:\w*[lqt] |emul ).*,r12$", asm, re.M),
        "local in use",
    )
    require(asm.count("LR_StoreWallRange_b0:") == 1, "wall entry")
    init = ""
    for value, local in [(0, "r3"), (1, "r13")]:
        asm, n = re.subn(rf"^mov {value},r12\nst r12,", f"st {local},", asm, flags=re.M)
        require(n >= 3, "too few literal stores")
        init += f"mov {value},{local}\n"
    return asm.replace("LR_StoreWallRange_b0:", init + "LR_StoreWallRange_b0:")


def unroll_spans(asm, factor=4):
    # Valid visplane indices are bounded by screen width. Clone the
    # scheduled loop, keeping all four loads after the preceding call.
    # r12 is a caller-local, preserved by the i960 register window.
    # The preheader enters only for x <= limit. For a group of k we
    # need x <= limit - (k-1). Fall through to the original scalar tail.
    # Fold the new x into both MEM displacements and outgoing g0.
    label = "LR_DrawPlanes_b12"
    head, rest = asm.split(label + ":\n")
    loop, tail = rest.split("LR_DrawPlanes_b13:\n")
    m = re.fullmatch(
        r"((?:ldob \d+\(r\d+\)\[(r\d+)\*1\],g[1-4]\n){4})mov \2,g0\n(callx _R_MakeSpans\n)addo 1,\2,\2\ncmpible \2,(r\d+),"
        + label
        + r"\n",
        loop,
    )
    require(m and not re.search(r"\br12\b", asm), "unexpected span loop or scratch")
    loads, x, call, limit = m.groups()
    require(2 <= factor <= 31 and loads.count(f"[{x}*1]") == 4, "span induction")
    bulk = f"subo {factor - 1},{limit},r12\ncmpibg {x},r12,{label}\n{label}_bulk:\n"
    for i in range(factor):
        bulk += re.sub(r"(?<=ldob )\d+", lambda s: str(int(s[0]) + i), loads)
        bulk += (f"addo {i},{x},g0\n" if i else f"mov {x},g0\n") + call
    bulk += f"addo {factor},{x},{x}\ncmpible {x},r12,{label}_bulk\ncmpibg {x},{limit},LR_DrawPlanes_b13\n"
    return head + bulk + label + ":\n" + loop + "LR_DrawPlanes_b13:\n" + tail


def lower(name, body):
    require(name in targets and digest(body) == reviewed["ir"][name], name)
    if name == "R_PointToAngle":
        body = sink_zero_test(body)
    elif name == "R_DrawSprite":
        # The clipping loop and its callees operate on drawsegs and
        # clipping buffers. The current sprite's x1/x2 are immutable.
        body = reuse_fields(body, "b0:", "}", {"%2", "%5"})
    elif name == "R_StoreWallRange":
        body = wall(body)
    else:
        body = plane_offsets(body)
    asm = Module(extended=True).compile(
        body, name, abi[name], digest(body), imports, {}
    )
    # Local register liveness, fallthroughs and label placement must be
    # reviewed again if the backend ever emits a different schedule.
    late = {"R_DrawPlanes": unroll_spans, "R_StoreWallRange": store_literals}
    if name in late:
        require(digest(asm) == reviewed["before_late_pass"][name], name)
        asm = late[name](asm)
    return ".text\n" + rename(asm) + "\n"


if __name__ == "__main__":
    out = Path(sys.argv[1])
    for unit, name in units.items():
        if name in targets:
            text = definition((out / (unit + ".ir")).read_text(), name)
            (out / (name + ".four.s")).write_text(lower(name, text))
    (out / "four-targets").write_text("\n".join(targets) + "\n")
