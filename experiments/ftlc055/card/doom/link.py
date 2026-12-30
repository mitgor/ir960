"""Fix seven common symbols outside the engine while retaining the 6 MiB zone."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

banks = [
    (
        0x600000,
        0x6E0000,
        {"_ir_wallpages": 0x28000, "_ir_lit": 0xA0000, "_ir_sparse": 0x10000},
    ),
    (
        0x7A0000,
        0x7D0000,
        {
            "_ir_background": 0xD200,
            "_ir_planedata": 0x8400,
            "_ir_lookup": 0xA000,
            "_ir_pixels": 0x8000,
        },
    ),
]


def run(*a):
    return subprocess.check_output(a, text=True)


def symbols(path):
    return {
        f[2]: int(f[0], 16)
        for f in map(str.split, run("i960-elf-nm", "-n", path).splitlines())
        if len(f) == 3
    }


def link(out, variant):
    source = out / (variant + ".o")
    common = symbols(source)
    raw = {}
    for mode, offset in [("sim", 0), ("hw", 0xC0000000)]:
        base = offset + 0x810000
        relocate = {}
        if variant == "port":
            for start, end, syms in banks:
                cursor = start + offset
                for name, length in syms.items():
                    assert common[name] == length, name
                    relocate[name] = cursor
                    cursor += length
                assert cursor <= end + offset
        p = out / (variant + "-" + mode)
        script = "\n".join(f"{key} = {value:#x};" for key, value in relocate.items())
        script += f"""
ENTRY(_doom_engine_entry)
SECTIONS {{
 . = {base:#x};
 .text : {{ *(.text*) }}
 . = ALIGN(16);
 .data : {{ *(.data*) *(.rodata*) }}
 . = ALIGN(16);
 .bss (NOLOAD) : {{ *(.bss*) *(COMMON) }}
 _end_image = .;
 ASSERT(. < {offset + 0x990000:#x}, "engine exceeds private range")
}}
"""
        p.with_suffix(".ld").write_text(script)
        run(
            "i960-elf-ld",
            "-T",
            p.with_suffix(".ld"),
            "-Map",
            p.with_suffix(".map"),
            "-o",
            p.with_suffix(".elf"),
            source,
        )
        run(
            "i960-elf-objcopy",
            "-O",
            "binary",
            p.with_suffix(".elf"),
            p.with_suffix(".bin"),
        )
        sym = symbols(p.with_suffix(".elf"))
        for k, v in relocate.items():
            assert sym[k] == v
        assert base <= sym["_doom_engine_entry"] < base + 0x80000
        assert base <= sym["_doom_engine_result"] <= sym["_end_image"] - 48
        data = p.with_suffix(".bin").read_bytes()
        raw[mode] = data
        print(variant, mode, len(data), hex(sym["_end_image"]), flush=True)
    # The only permitted relocation differences between model and card are high address bits.
    assert len(raw["sim"]) == len(data) and len(data) % 4 == 0
    for i in range(0, len(data), 4):
        a, b = [int.from_bytes(raw[v][i : i + 4], "little") for v in ("sim", "hw")]
        assert a == b or (b - a == offset and 0x600000 <= a < 0x990000), (
            i,
            hex(a),
            hex(b),
        )
    record = {
        "source_wad_profile": "freedoom1",
        "destination": hex(base),
        "entry_address": hex(sym["_doom_engine_entry"]),
        "file_bytes": len(data),
        "memory_bytes": sym["_end_image"] - base,
        "relocated_sha256": hashlib.sha256(data).hexdigest(),
        "tables": relocate,
    }
    p.with_suffix(".json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    for key in ["port", "o3"]:
        link(Path(sys.argv[1]), key)
