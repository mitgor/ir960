"""Produce paired C ABI probes and a deliberately high-pressure SSA loop."""

import re
import sys
from pathlib import Path

out = Path(sys.argv[1])
root = Path(sys.argv[2])
fifo = (root / "rtems/accele160/doom_dma/key_fifo.h").read_text()
slot = re.search(r"unsigned base=([^;]+);", fifo)[1]
helper = f"unsigned fifo_base(unsigned seq){{return {slot};}}\n"
(out / "fifo.c").write_text(helper)
(out / "fifo-caller.c").write_text(f"""
extern unsigned fifo_base(unsigned);
unsigned inline_fifo(unsigned seq){{return {slot};}}
unsigned call_fifo(unsigned seq){{return fifo_base(seq);}}
""")
bridge = []
caller = []
for n in range(9):
    decl = ", ".join(f"unsigned x{i}" for i in range(n)) or "void"
    args = ", ".join(f"x{i}" for i in range(n))
    rev = ", ".join(f"x{i}" for i in reversed(range(n)))
    value = "17" + "".join(f"+{i + 1}u*x{i}" for i in range(n))
    bridge.append(f"""
extern __attribute__((import_module("env"),import_name("gcc{n}"))) unsigned gcc{n}({decl});
unsigned bridge{n}({decl}) {{ return gcc{n}({rev}) ^ ({value}); }}
""")
    caller.append(f"""
extern unsigned bridge{n}({decl});
extern unsigned fifo_base(unsigned);
unsigned gcc{n}({decl}) {{ return fifo_base({value}) + ({value}); }}
unsigned start{n}({decl}) {{ return bridge{n}({args}) + ({value}); }}
""")
(out / "bridge.c").write_text("".join(bridge))
(out / "caller-probe.c").write_text("".join(caller))
# Twenty-four simultaneously live values, with two exchanged on each edge.
body = [
    "func __ftl_export.pressure(i64, i32) -> i32 {",
    "b0:",
    "  %0:i64 = Arg #0",
    "  %1:i32 = Arg #1",
]
for j in range(24):
    body.extend(
        [f"  %{10 + j}:i64 = Add %0, {4 * j}", f"  %{40 + j}:i32 = Load.i32 %{10 + j}"]
    )
body += [
    "  Br b1",
    "b1:",
    "  %70:i32 = Phi [b0: %40], [b1: %71]",
    "  %71:i32 = Phi [b0: %41], [b1: %70]",
    "  %72:i32 = Phi [b0: %1], [b1: %73]",
    "  %73:i32 = Add %72, -1",
    "  %74:i32 = Ne %73, 0",
    "  CondBr %74, b1, b2",
    "b2:",
    "  %80:i32 = Sub %70, %71",
]
for i in range(22):
    body.append(f"  %{81 + i}:i32 = Add %{80 + i}, %{42 + i}")
body += ["  Ret %102", "}"]
(out / "pressure.ir").write_text("\n".join(body) + "\n")

# Preserve the same opaque call boundary in the GCC-only control.
(out / "control-bridge.c").write_text(
    re.sub(r"__attribute__.*? unsigned gcc", "unsigned gcc", "".join(bridge))
)
called = (
    "\n".join(body)
    .replace("pressure(", "pressure_call(")
    .replace("  %73:i32", "  %75:i32 = Call @gcc0\n  %73:i32")
    .replace("  Ret %102", "  %103:i32 = Xor %102, %75\n  Ret %103")
)
(out / "pressure-call.ir").write_text(called + "\n")
