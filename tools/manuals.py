#!/usr/bin/env python3
"""Build a linked Markdown library from the i960 project's local Intel PDFs."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960"
MANUALS = json.loads((ROOT / "docs/i960/manuals.json").read_text())


def catalog(local=False):
    lines = [
        "# Intel i960 manual library",
        "",
        "[Source inventory and mirrors](" + BASE + "/README.md)",
        "",
        "Start with the 80960RS datasheet for the target, the Jx manual for instructions and the assembler guide for syntax. The 273164 update cover lists RM/RN. Verify individual errata against the RS stepping.",
        "",
    ]
    if not local:
        lines.extend(
            [
                "[Documentation](../README.md) · [Architecture](architecture.md) · [Optimization priorities](optimization.md) · [Assembler](assembler.md) · [Instructions](instructions.md)",
                "",
                "Use [the converter](../../tools/manuals.py) with Poppler and a local i960 checkout to generate searchable page-by-page Markdown in the ignored build directory. Run from IR960.",
                "",
                "```sh",
                "python3 tools/manuals.py ../i960/docs/reference/intel-i960",
                "```",
                "",
                "Open `build/manuals/README.md`. The [manifest](manuals.json) pins each PDF by checksum and page count. Use the linked originals for diagrams and typography. Text extraction can lose symbols, subscripts and table alignment.",
                "",
            ]
        )
    lines.extend(
        [
            "| Intel publication | Guide | Pages | What to look up |",
            "|---|---|---:|---|",
        ]
    )
    for item in MANUALS:
        file = item["file"]
        target = f"{Path(file).stem}/README.md" if local else f"{BASE}/{file}"
        lines.append(
            f"| {file.split('-')[0]} | [{item['title']}]({target}) | {item['pages']} | {item['topic']} |"
        )
    return "\n".join(lines) + "\n"


def convert(source, dest, item):
    pdf = source / item["file"]
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != item["sha256"]:
        raise ValueError(f"{pdf}: checksum mismatch")
    pages = (
        subprocess.check_output(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"]
        )
        .decode()
        .removesuffix("\f")
        .split("\f")
    )
    if len(pages) != item["pages"]:
        raise ValueError(f"{pdf}: unexpected page count {len(pages)}")
    directory = dest / pdf.stem
    directory.mkdir(parents=True, exist_ok=True)
    links = [
        f"# {item['title']}",
        "",
        "[All manuals](../README.md)",
        "",
        item["topic"],
        "",
    ]
    chunk = 20
    for start in range(0, len(pages), chunk):
        first, last = start + 1, min(start + chunk, len(pages))
        label = f"Pages {first}–{last}"
        file = f"{first:04}.md"
        nav = ["[All manuals](../README.md)", "[Contents](README.md)"]
        if start:
            nav.append(f"[Previous]({first - chunk:04}.md)")
        if last < len(pages):
            nav.append(f"[Next]({last + 1:04}.md)")
        lines = [f"# {item['title']} · {label}", "", " · ".join(nav), ""]
        links.append(f"- [{label}]({file})")
        for number in range(first, last + 1):
            # Preserve columns and treat PDF text as inert, including Markdown syntax.
            body = pages[number - 1].strip("\n").rstrip()
            fence = "`" * max([3] + [len(s) + 1 for s in re.findall(r"`+", body)])
            lines.extend(
                [
                    f"## Page {number}",
                    "",
                    f"[Original PDF]({BASE}/{pdf.name}#page={number})",
                    "",
                    fence + "text",
                    body or "(No extractable text)",
                    fence,
                    "",
                ]
            )
        lines.append(" · ".join(nav))
        (directory / file).write_text("\n".join(lines) + "\n")
    (directory / "README.md").write_text("\n".join(links) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "source", type=Path, help="directory with the original PDF files"
    )
    args = parser.parse_args()
    dest = ROOT / "build/manuals"
    for item in MANUALS:
        print(item["title"], flush=True)
        convert(args.source.resolve(), dest, item)
    (dest / "README.md").write_text(catalog(local=True))
    print(dest / "README.md")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
