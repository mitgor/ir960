"""Offline checks for source distributions, upstream detection and navigation."""

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from tools import manuals

ROOT = Path(__file__).resolve().parents[1]
PIN = (ROOT / "ftlc.rev").read_text().strip()


class Distribution(unittest.TestCase):
    def test_manual_catalog(self):
        self.assertEqual((ROOT / "docs/i960/README.md").read_text(), manuals.catalog())
        self.assertEqual(len(manuals.MANUALS), 16)
        self.assertEqual(sum(m["pages"] for m in manuals.MANUALS), 3699)
        for manual in manuals.MANUALS:
            self.assertRegex(manual["sha256"], r"^[0-9a-f]{64}$")

    def test_document_links(self):
        paths = [
            *ROOT.glob("*.md"),
            *ROOT.glob("docs/**/*.md"),
            *ROOT.glob("results/*.md"),
            *ROOT.glob("ports/**/*.md"),
        ]
        for path in paths:
            for dest in re.findall(r"\]\(([^)]+)\)", path.read_text()):
                if dest.startswith(("https://", "http://")):
                    continue
                name, _, fragment = dest.partition("#")
                target = path.parent / name if name else path
                with self.subTest(page=path.name, link=dest):
                    self.assertTrue(target.exists(), dest)
                    if fragment:
                        headings = re.findall(r"^#+ (.+)$", target.read_text(), re.M)
                        self.assertIn(
                            fragment,
                            [
                                re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-")
                                for h in headings
                            ],
                        )

    def test_instruction_pages(self):
        index = (ROOT / "docs/i960/instructions.md").read_text()
        groups = re.findall(r"^\| 6\.2\.(\d+) ", index, re.M)
        self.assertEqual(list(map(int, groups)), list(range(1, 70)))
        pages = {m["file"]: m["pages"] for m in manuals.MANUALS}
        for guide in (ROOT / "docs/i960").glob("*.md"):
            text = guide.read_text()
            refs = dict(re.findall(r"^\[([\w-]+)\]: (\S+)", text, re.M))
            for label in re.findall(r"\]\[([\w-]+)\]", text):
                self.assertIn(label, refs)
            for url in refs.values():
                if "#page=" in url:
                    path, page = url.split("#page=")
                    self.assertIn("/mitgor/i960-rtems/", path)
                    self.assertTrue(1 <= int(page) <= pages[Path(path).name])

    def test_all_reports_indexed(self):
        guide = (ROOT / "docs/improvements.md").read_text()
        for path in (ROOT / "results").glob("*.md"):
            self.assertIn(f"](../results/{path.name})", guide)
            self.assertIn("[All studies]", path.read_text())

    def test_frontend_pin(self):
        self.assertRegex(PIN, r"^[0-9a-f]{40}$")
        if (ROOT / ".git").exists() and shutil.which("git"):
            entry = subprocess.check_output(
                ["git", "ls-files", "-s", "vendor/ftlc"], cwd=ROOT, text=True
            )
            self.assertEqual(entry.split()[:2], ["160000", PIN])

    @unittest.skipUnless(shutil.which("git"), "requires Git")
    def test_local_update_status(self):
        # A temporary repository exercises the same ls-remote parser as GitHub.
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "tools").mkdir()
            script = folder / "tools/check-ftlc.py"
            shutil.copyfile(ROOT / "tools/check-ftlc.py", script)
            remote = folder / "example"
            args = [sys.executable, script, "--local", remote, "--json"]

            def status():
                return subprocess.run(args, text=True, capture_output=True)

            pin = folder / "ftlc.rev"
            pin.write_text(PIN)
            self.assertEqual(status().returncode, 2)
            subprocess.run(["git", "init", "-q", remote], check=True)
            self.assertEqual(status().returncode, 2)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=Test",
                    "-c",
                    "user.email=test@example.invalid",
                    "commit",
                    "--allow-empty",
                    "-qm",
                    "test",
                ],
                cwd=remote,
                check=True,
            )
            changed = status()
            self.assertEqual(changed.returncode, 1)
            self.assertEqual(pin.read_text(), PIN)
            pin.write_text(json.loads(changed.stdout)["head"] + "\n")
            current = status()
            self.assertEqual(current.returncode, 0)
            self.assertFalse(json.loads(current.stdout)["changed"])
