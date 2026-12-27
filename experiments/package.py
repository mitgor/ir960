"""Pad test images using the project RAM1 format. No card or deployment access."""

import hashlib
import json
import os
import sys
from pathlib import Path

from manifest import describe

out = Path(sys.argv[1]) / "runner"
base = (
    Path(os.environ["I960_ROOT"])
    / "artifacts/experiments/accele160-doom-host-saves/ram1"
)
control = (base / "runner-page.bin").read_bytes()
assert (
    hashlib.sha256(control).hexdigest()
    == "db0a227250326c642be85a7e4110841f5e213412e2d6a62d8ecea6ea0431b930"
)
mode = json.loads((base / "runner-mode.json").read_text())
for variant in ["original", "gcc", "ir"]:
    folder = out / variant
    binary = (folder / "runner.bin").read_bytes()
    sym = {
        s[2]: int(s[0], 16)
        for s in map(str.split, (folder / "runner.symbols").read_text().splitlines())
        if len(s) == 3
    }
    assert sym["_ram_payload_entry"] == 0xC0710000
    assert sym["_runner_bss_end"] <= 0xC07D0000 and 0 < len(binary) <= 0xC0000
    a, b = [sym["_engine_blob_" + k] - 0xC0710000 for k in ("start", "end")]
    assert hashlib.sha256(binary[a:b]).hexdigest() == mode["engine_sha256"]
    image = binary.ljust((len(binary) + 4095) & ~4095, b"\0")
    manifest = describe(image, 0)
    if variant == "original":
        assert image == control and manifest == json.loads(
            (base / "runner-manifest.json").read_text()
        )
    (folder / "runner-page.bin").write_bytes(image)
    (folder / "runner-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (folder / "runner-mode.json").write_text(json.dumps(mode, indent=2) + "\n")
