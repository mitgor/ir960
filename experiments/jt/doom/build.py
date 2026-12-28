"""Rebuild matching GCC and IR960 substitutions using the recorded v20 inputs."""

import json
from pathlib import Path
import sys
import subprocess
from experiments.ten import lower as ten
from experiments.next import lower as nxt
from experiments.swift.lower import generate
from modules import Module, definition
from jt import schedule_transfers
from experiments.six.record import sha


def build(root, directory_name="jtbench"):
    out = root / directory_name
    pins = json.loads(Path("results/swift.json").read_text())
    for name in ("swift", "gcc30"):
        assert (
            sha(root / "swift" / (name + ".o"))
            == pins["doom"]["640"]["runs"][name]["image_sha256"]
        )
    for directory, jt in (("general", False), ("jt", True)):
        dest = out / directory
        dest.mkdir(exist_ok=True)
        for spec in (
            "FixedMul:ii",
            "doom_span:pppiiii",
            "doom_screen_copy:pp",
            "P_AproxDistance:ii",
            "R_PointOnSide:iip",
            "doom_nl_memcpy:ppi->p",
            "doom_nl_memset:pii->p",
            "doom_column_c:p",
            "boxes",
        ):
            name = spec.split(":")[0]
            options = (
                ["--internal", "--import-word", "FixedMul:ii"]
                if name != "boxes"
                else []
            )
            exports = [spec] if name != "boxes" else ["M_ClearBox:p", "M_AddToBox:pii"]
            with (dest / (name + ".ir.s")).open("w") as stream:
                subprocess.run(
                    [
                        sys.executable,
                        "ir960.py",
                        *(["--jt"] if jt else []),
                        *options,
                        root / (name + ".ir"),
                        *exports,
                    ],
                    stdout=stream,
                    check=True,
                )
        ten.generate(root, dest, "--three", jt)
        manifest = json.loads(Path("experiments/next/reviewed.json").read_text())
        for u, n in nxt.units.items():
            body = definition((root / "next" / (u + ".ir")).read_text(), n)
            assert nxt.digest(body) == manifest[n]
            if n == "R_DrawPlanes":
                body = nxt.plane_offsets(body)
            asm = Module(extended=True, jt=jt).compile(
                body, n, nxt.abi[n], nxt.digest(body), nxt.imports, {}
            )
            (dest / (n + ".ir.s")).write_text(".text\n" + nxt.rename(asm) + "\n")
    for level in ("o2", "o3", "plain"):
        dest = out / level
        for collection, folder in ((ten.units, dest), (nxt.units, dest / "next")):
            for unit, names in collection.items():
                gcc = (folder / (unit + ".gcc.s")).read_text()
                for n in names if isinstance(names, list) else [names]:
                    text = nxt.gcc_body(gcc, n)
                    if collection is ten.units:
                        text = ten.rename(text)
                        if unit == "am_map" and level == "o3":
                            # GCC renumbers private statics at O3. Bind to the shared base.
                            for old, new in (
                                ("_fl.7", "_fl.10"),
                                ("_fuck.6", "_fuck.9"),
                                ("_l.8", "_l.11"),
                            ):
                                assert ".bss\t" + old + "," in gcc
                                text = text.replace(old, new)
                    (dest / (n + ".gcc.s")).write_text(text)
    for name, code in generate(root).items():
        assert code == (root / "swift" / (name + ".swift.s")).read_text()
        if name in ("R_DrawSpanLow", "R_DrawColumnLow", "R_MapPlane"):
            new = schedule_transfers(code)
            print(
                name,
                sum(x != y for x, y in zip(code.splitlines(), new.splitlines())) // 2,
                "scheduled transfers",
            )
            assert new != code
            (out / (name + ".late.s")).write_text(new)


if __name__ == "__main__":
    build(Path(sys.argv[1]))
