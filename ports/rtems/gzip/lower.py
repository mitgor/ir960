"""Lower the reviewed ILP32 gzip module using the RTEMS exporter."""

import sys
import hashlib
import json
from pathlib import Path
import re
from modules import Module, definition

ABI = dict(
    gz_byte="pi",
    gz_crc="pip",
    gz_rev="ii",
    gz_put="piii",
    gz_symbol="pii",
    gz_length="pii",
    gz_distance="pii",
    gz_match="piii",
    gz_block="pipp",
    gz_encode="pipp",
    gz_get="pii",
    gz_read_length="pii",
    gz_unpack="pipi",
    gz_decode="pipp",
)


def generate(out, tuned=False, jt=False, packed=False, compact=False):
    text = (out / "codec.ir").read_text()
    bodies = {k: definition(text, k) for k in ABI}
    signatures = {k: ("i" * len(v), "i32") for k, v in ABI.items()}
    digests = {k: hashlib.sha256(v.encode()).hexdigest() for k, v in bodies.items()}
    if digests != json.loads(Path(__file__).with_name("reviewed.json").read_text()):
        raise ValueError("unreviewed gzip IR")
    data = []
    if tuned:
        from ports.rtems.gzip.tune import specialize

        data = specialize(out, bodies)
    lines = [".text"]
    for k, v in bodies.items():
        # FTLC merged adjacent word constants. Split only these reviewed
        # zero-extended pairs back into little-endian 32-bit stores.
        fresh = iter(range(10000, 11000))

        def split(m):
            base, val = m.groups()
            addr = f"%{next(fresh)}"
            return f"  Store.i32 {base}, {val}\n  {addr}:i64 = Add {base}, 4\n  Store.i32 {addr}, 0"

        v = re.sub(r"^  Store.i64 (%\d+), (0|559903)$", split, v, flags=re.M)
        v = re.sub(r"= Not (%\d+)", r"= Xor \1, -1", v)
        lines.append(
            Module(extended=True, extra_locals=True, jt=jt).compile(
                v, k, ABI[k], hashlib.sha256(v.encode()).hexdigest(), signatures, {}
            )
        )
    asm = "\n".join(lines + data) + "\n"
    if tuned and jt:
        from ports.rtems.gzip.jt_tuned import optimize

        asm = optimize(asm, packed, compact=compact)
    (out / "ir.s").write_text(asm)


if __name__ == "__main__":
    compact = "--jt-compact" in sys.argv
    generate(
        Path(sys.argv[1]),
        "--tuned" in sys.argv or compact,
        "--jt" in sys.argv or "--jt-packed" in sys.argv or compact,
        "--jt-packed" in sys.argv or compact,
        compact,
    )
