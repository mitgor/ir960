"""Instrument a private copy of the platform emulator, one IP per CPU step."""

import sys
from pathlib import Path
import subprocess


def build(src, dest, probe=None):
    dest.mkdir()
    for name in ("third_party", "board_memory.h", "build.sh"):
        (dest / name).symlink_to(src / name)
    text = (src / "runner.cc").read_text()
    marker = "\n        core.cycle();"
    if text.count(marker) != 1:
        raise ValueError("unexpected emulator dispatch")
    (dest / "runner.cc").write_text(
        text.replace(
            marker,
            (
                probe
                or """
        if (ip >= 0xc0710000 && ip < 0xc078f000)
            std::printf("ip %08x\\n", unsigned(ip));"""
            )
            + marker,
        )
    )
    subprocess.run(["sh", dest / "build.sh"], check=True)


if __name__ == "__main__":
    build(*(Path(x).resolve() for x in sys.argv[1:]))
