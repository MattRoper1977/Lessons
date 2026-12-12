"""Run with python -I tools/catalogue/test_download_split.py. No school data needed."""
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("split", Path(__file__).with_name("preview_download_split.py"))
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)
ZIP = "Sample and test/small + pack.zip"
SLIDE = "Classes/term.pptx"
PDF = "Classes/term.pdf"
OTHER = "Charts/cover.docx"


def folder_contents(folder):
    return {name: path.read_bytes() for name, path in app.inventory(folder).items()}


class TestSplit(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        self.source = self.home / "education-lessons"
        self.out = self.home / "preview"
        self.source.mkdir()
        self.table = {}
        for rank, name in enumerate([ZIP, SLIDE, PDF, OTHER], 1):
            path = self.source / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b"dummy bytes " + name.encode())
            content = path.read_bytes()
            oid = hashlib.sha1(b"blob %d\x00" % len(content) + content, usedforsecurity=False).hexdigest()
            self.table[name] = (rank, len(content), oid)
        (self.source / "index.html").write_text('<a href="Sample%20and%20test/small%20%2B%20pack.zip">ZIP</a>')
        (self.source / "extra.docx").write_bytes(b"unreviewed")
        (self.source / "resources.json").write_text("[]")
        self.start = folder_contents(self.source)
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def test_reviewed_allowlist(self):
        approved = app.allowlist()
        totals = [(71, 300938048), (1686, 528195019), (4477, 941345054), (5096, 1067117337)]
        for level, target in enumerate(totals, 1):
            sizes = [n for r, n, _ in approved.values() if r <= level]
            self.assertEqual((len(sizes), sum(sizes)), target)

    def test_scope_and_dry_run(self):
        for level, name in enumerate(app.SCOPES, 1):
            selected = app.choose(app.inventory(self.source), name, self.table, [])
            self.assertEqual(len(selected), level)
            self.assertNotIn("extra.docx", selected)
        with patch.object(app, "allowlist", return_value=self.table):
            app.split(self.source, "zips", [], None)
        self.assertEqual(self.start, folder_contents(self.source))
        self.assertFalse(self.out.exists())

    def test_roundtrip(self):
        with patch.object(app, "allowlist", return_value=self.table):
            app.split(self.source, "all-non-spring", [], self.out)
            files, records = app.verify(self.out)
            app.http_check(files, records)
            self.assertIn("small%20%2B%20pack.zip", (self.out / "routes.csv").read_text())
            dest = self.home / "restore"
            app.new_folder(dest, self.out, lambda target: app.copies(files, records, target, False))
            self.assertEqual(self.start, folder_contents(dest))
            self.assertEqual(self.start, folder_contents(self.source))
            self.assertTrue((self.out / "core/extra.docx").is_file())

    def test_scenarios_match_each_subset(self):
        with patch.object(app, "allowlist", return_value=self.table):
            app.split(self.source, "all-non-spring", [], self.out)
            meta = json.loads((self.out / "preview.json").read_text())
            self.assertEqual(meta["scenarios"]["all-non-spring"], meta["summary"])
            total = sum(map(len, self.start.values()))
            for name, level in app.SCOPES.items():
                n = sum(size for rank, size, _ in self.table.values() if rank <= level)
                self.assertEqual(meta["scenarios"][name], {
                    "files": len(self.start), "input_bytes": total, "downloads": level,
                    "download_bytes": n, "core_bytes": total - n, "margin_to_800MB": app.BUDGET - total + n})
            meta["scenarios"]["zips"]["downloads"] += 1
            (self.out / "preview.json").write_text(json.dumps(meta))
            with self.assertRaises(ValueError):
                app.verify(self.out)

    def test_reject_changed_file_even_same_length(self):
        old = self.start[ZIP]
        (self.source / ZIP).write_bytes(b"X" + old[1:])
        with patch.object(app, "allowlist", return_value=self.table), self.assertRaises(ValueError):
            app.split(self.source, "zips", [], self.out)
        self.assertFalse(self.out.exists())

    def test_reject_missing_download_and_unknown_names(self):
        (self.source / ZIP).unlink()
        for names in [[], ["extra.docx"], ["../bad.zip"], [SLIDE]]:
            with self.assertRaises(ValueError):
                app.choose(app.inventory(self.source), "zips", self.table, names)

    def test_spring_and_archive_protected(self):
        for row in [{"halfTerm": "Spring 1", "file": PDF}, {"halfTerm": "Spring 2", "files": [{"path": PDF}]},
                    {"files": [{"halfTerm":"S1", "path": "/Lessons/" + PDF}]},
                    {"file": "./" + PDF, "download": "pinned"},
                    {"files": [{"path": PDF, "download": "pinned"}]}]:
            (self.source / "resources.json").write_text(json.dumps([row]))
            with self.assertRaises(ValueError):
                app.choose(app.inventory(self.source), "all-non-spring", self.table, [])

    def test_output_cannot_replace_input(self):
        for dest in (self.source, self.source / "new"):
            with self.assertRaises(ValueError):
                app.new_folder(dest, self.source, lambda folder: None)
        self.assertEqual(self.start, folder_contents(self.source))

    def test_copy_failure_leaves_no_staged_files(self):
        with patch.object(app, "allowlist", return_value=self.table):
            with patch.object(app.shutil, "copyfile", side_effect=OSError("disk full")):
                with self.assertRaises(OSError):
                    app.split(self.source, "zips", [], self.out)
        self.assertEqual([self.source], list(self.home.iterdir()))
        self.assertEqual(self.start, folder_contents(self.source))

    def test_tampering_fails_closed(self):
        with patch.object(app, "allowlist", return_value=self.table):
            app.split(self.source, "zips", [ZIP], self.out)
            for name in ["routes.csv", "core/index.html", "downloads/" + ZIP]:
                p = self.out / name
                original = p.read_bytes()
                p.write_bytes(original + b"!")
                with self.assertRaises(ValueError):
                    app.verify(self.out)
                p.write_bytes(original)

    def test_symlinks_rejected(self):
        try:
            (self.source / "shortcut.pdf").symlink_to(self.source / PDF)
        except OSError:
            self.skipTest("Cannot create a test symlink in this environment.")
        with self.assertRaises(ValueError):
            app.inventory(self.source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
