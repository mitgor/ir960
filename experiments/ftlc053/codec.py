"""Re-run the same fixed gzip members and cold caches on both exporters."""

from pathlib import Path
import hashlib
import json
import shutil
import sys
from ports.rtems.gzip.cache import cases, read, replay


def record(root, out):
    reference = read("jt-tuned.json")
    inputs = cases((root / "gzip-fast/compiler.bin").read_bytes())
    packed = read("packed.json")
    assert packed["inputs"] == reference["inputs"]
    variants = {v: reference["runs"][v] for v in ("gcc", "hot", "o3", "o3u")}
    for v in (*variants, "packed"):
        for ext in (".elf", ".sym"):
            shutil.copy(root / "cache" / (v + ext), out / "gzip")
    variants.update(packed=packed["runs"]["ir"], port=packed["runs"]["ir"])
    hashes = {
        v: hashlib.sha256((out / "gzip" / (v + ".elf")).read_bytes()).hexdigest()
        for v in variants
    }
    # This compatibility study requires identical bytes before reusing sizes.
    assert hashes["packed"] == hashes["port"]
    result = replay(root, out / "gzip", variants, reference, inputs)
    assert result["packed"] == result["port"]
    (out / "gzip.json").write_text(
        json.dumps(
            dict(elf_sha256=hashes, inputs=reference["inputs"], runs=result), indent=2
        )
        + "\n"
    )


if __name__ == "__main__":
    record(*(Path(p).resolve() for p in sys.argv[1:]))
