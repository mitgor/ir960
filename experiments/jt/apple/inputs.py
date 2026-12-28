"""Reproduce the native FTLC benchmark's optional fixed-block codec inputs."""

import hashlib
import json
from pathlib import Path
import shutil
import struct
import sys

from ports.rtems.gzip.prepare import cases


def prepare(root, output):
    reference = json.loads(Path("ports/rtems/gzip/packed.json").read_text())
    codec = Path("ports/rtems/gzip/codec.c")
    data = cases((root / "gzip-fast/compiler.bin").read_bytes())
    assert hashlib.sha256(codec.read_bytes()).hexdigest() == reference["codec_sha256"]
    rows = []
    for name, value in data.items():
        assert hashlib.sha256(value).hexdigest() == reference["inputs"][name]["sha256"]
        rows.append("{" + ",".join(map(hex, struct.unpack("<1024I", value))) + "}")
    output.mkdir(exist_ok=True, parents=True)
    (output / "inputs.h").write_text(
        "static unsigned inputs[4][1024]={\n" + ",\n".join(rows) + "};\n"
    )
    shutil.copyfile(codec, output / "codec.c")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]))
