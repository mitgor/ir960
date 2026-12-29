"""Apply the same reviewed JT passes to both versions of the IR."""

import sys
from pathlib import Path

from experiments.jt.next.work import codec, kernel, prepare
from ports.rtems.gzip.lower import generate


def rebuild(r, out, fresh):
    prepare(r, out)
    for path in sorted((out / "next").glob("*.s")):
        (out / "prior" / path.name).write_bytes(path.read_bytes())
        path.write_text(kernel(path.stem, (fresh / "nine" / path.name).read_text()))
    generate(fresh / "gzip", tuned=True, jt=True, packed=True, compact=True)
    target = out / "codec/ir.s"
    (out / "prior-codec.s").write_bytes(target.read_bytes())
    target.write_text(codec((fresh / "gzip/ir.s").read_text()))


if __name__ == "__main__":
    rebuild(*map(Path, sys.argv[1:]))
