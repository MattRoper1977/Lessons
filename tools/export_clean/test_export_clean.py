"""Synthetic regressions. Run with python3 tools/export_clean/test_export_clean.py."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

import clean_exports
import repack_zips as packs
import rules


class ScienceLinks(unittest.TestCase):
    source = "https://github.com/MattRoper1977/Lessons/blob/main/Science_Example/Build/test.html"
    target = "https://madebymatt.uk/Lessons/Science/Build/test.html"

    def setUp(self):
        self.addCleanup(rules.set_science_folder)
        rules.set_science_folder("Science_Example")

    def test_visible_and_split_text(self):
        for text, expected in [
            (self.source, self.target),
            (self.source.replace("main/", "main/\n"), self.target),
            ("../Science_Example/Grow/a.html", "../Science/Grow/a.html"),
            ("Science_Example/Launch/t.pdf", "Science/Launch/t.pdf"),
            ("/Lessons/Science_Example/index.html", "/Lessons/Science/index.html"),
            ("Monday P3, 11:00-11:40. Next", "Next"),
            ("Lesson A on Tuesday 12:40–13:20", "Lesson A in its usual slot"),
            ("Source file Git blob: " + "a" * 40 + ". OK", "OK"),
            ("Historical conversion source: " + "b" * 40 + ".", ""),
        ]:
            self.assertEqual(rules.clean_text(text, "staff"), expected)
            start, end, replacement = rules.rule_matches(text, "staff")
            self.assertEqual(text[:start] + replacement + text[end:], expected)
            self.assertIsNone(rules.rule_matches(expected, "staff"))

    def test_boundaries(self):
        for uri in ["https://example.org/Science_Example/Build/x.html",
                    "https://example.org/?ref=" + self.source,
                    "https://github.com/MattRoper1977/Other/blob/main/Science_Example/x",
                    "Science_Club/Build/test.html", "Science_Grow/a", "OtherScience_Example/x"]:
            self.assertEqual(rules.clean_uri(uri), uri)
            self.assertEqual(rules.clean_text(uri, "staff"), uri)
        with self.assertRaises(ValueError):
            rules.set_science_folder("Science_Build")
        rules.set_science_folder()
        self.assertEqual(rules.clean_uri(self.source), self.source)

    def test_pdf_annotation(self):
        import pymupdf
        suffix = "?ref=Science_Example/test#slide3"
        external = "https://example.org/Science_Example/Build/test.html"
        with pymupdf.open() as doc:
            page = doc.new_page()
            for y, uri in enumerate([self.source + suffix, external]):
                page.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(5, 5+y*30, 60, 20+y*30),
                                  "uri": uri})
            data = clean_exports.clean_pdf(doc.tobytes(), "sample.pdf")
        with pymupdf.open(stream=data, filetype="pdf") as result:
            links = [link["uri"] for link in result[0].get_links()]
            self.assertEqual(links, [self.target + suffix, external])
        self.assertEqual(clean_exports.clean_pdf(data, "sample.pdf"), data)


class Packs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(tmp.name)
        self.root = Path("Example Pack")
        self.a, self.b = [self.root / d / "lesson é.pdf" for d in ("A", "B")]
        for path in (self.a, self.b):
            path.parent.mkdir(parents=True)
            path.write_bytes(b"same")
        self.z = self.root / "downloads/test.zip"
        self.z.parent.mkdir()
        self.member = "pack/" + self.a.name
        with zipfile.ZipFile(self.z, "w") as z:
            z.comment = b"archive"
            info = zipfile.ZipInfo(self.member, (2026, 9, 6, 9, 12, 0))
            info.comment = b"member"
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, b"same")
            z.writestr("other/" + self.a.name, b"different")
            z.writestr("SOURCE_MAPPING.json", b"historical")
        self.idx = self.root / "DOWNLOAD_INDEX.json"
        self.sums = self.root / "SHA256SUMS.txt"
        self.outside = Path("outside.pdf")
        self.outside.write_bytes(b"same")

    def prepare(self, indexed=True):
        row = {"file": "downloads/test.zip", "bytes": self.z.stat().st_size,
               "sha256": packs.sha(self.z.read_bytes())}
        if indexed:
            row["members"] = {self.member: "A/" + self.a.name}
        self.idx.write_text(json.dumps({"archives": [row]}, indent=2, ensure_ascii=False) + "\n")
        self.sums.write_text(self.checks())
        for args in [["init", "-q"], ["add", "."],
                     ["-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                      "commit", "-qm", "synthetic"]]:
            subprocess.run(["git", *args], check=True)
        self.a.write_bytes(b"clean A")
        subprocess.run(["git", "add", str(self.a)], check=True)
        self.outside.write_bytes(b"unrelated")

    def checks(self):
        return "".join(f"{packs.sha(p.read_bytes())}  {p.relative_to(self.root)}\n"
                       for p in [self.a, self.b, self.z, self.idx])

    def apply(self, *opts):
        with contextlib.redirect_stdout(io.StringIO()):
            packs.main(["--base", "HEAD", str(self.root), *opts])

    def test_indexed_twins(self):
        self.prepare()
        self.b.write_bytes(b"clean B")
        original = self.z.read_bytes()
        self.apply()
        self.assertEqual(self.z.read_bytes(), original)
        self.apply("--write")
        with zipfile.ZipFile(self.z) as z, zipfile.ZipFile(io.BytesIO(original)) as old:
            self.assertEqual(z.namelist(), old.namelist())
            self.assertEqual(z.comment, old.comment)
            for attr in ("date_time", "comment", "external_attr", "compress_type"):
                self.assertEqual(getattr(z.getinfo(self.member), attr), getattr(old.getinfo(self.member), attr))
            self.assertEqual(z.read(self.member), b"clean A")
            self.assertEqual(z.read("other/" + self.a.name), b"different")
            self.assertEqual(z.read("SOURCE_MAPPING.json"), b"historical")
            self.assertIsNone(z.testzip())
        row = json.loads(self.idx.read_text())["archives"][0]
        self.assertEqual((row["sha256"], row["bytes"]), (packs.sha(self.z.read_bytes()), self.z.stat().st_size))
        self.assertEqual(self.sums.read_text(), self.checks())
        self.assertEqual(self.outside.read_bytes(), b"unrelated")
        self.assertEqual(packs.plan("HEAD", [str(self.root)]), {})

    def test_ambiguous_unchanged_twin(self):
        self.prepare(False)
        originals = {p: p.read_bytes() for p in [self.z, self.idx, self.sums]}
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            self.apply("--write")
        for path, data in originals.items():
            self.assertEqual(path.read_bytes(), data)

    def test_sums_do_not_follow_identical_bytes(self):
        path = self.a.parent / "SHA256SUMS.txt"
        old, new = packs.sha(b"same"), packs.sha(b"changed")
        lines = f"{old}  {self.a.name}\r\n{old}  other.pdf\r\n"
        path.write_bytes(lines.encode())
        clean_exports.update_sums(self.a.parent, [(self.a.name, old, new)])
        self.assertEqual(path.read_bytes(), lines.replace(old, new, 1).encode())

    def test_stale_index(self):
        self.prepare()
        with zipfile.ZipFile(self.z, "a") as archive:
            archive.writestr("extra.txt", b"keep")
        original = self.z.read_bytes()
        with self.assertRaisesRegex(ValueError, "index differs"):
            self.apply("--write")
        self.assertEqual(self.z.read_bytes(), original)

    def test_unique_legacy_copy(self):
        self.b.write_bytes(b"distinct")
        self.prepare(False)
        self.apply("--write")
        with zipfile.ZipFile(self.z) as z:
            self.assertEqual(z.read(self.member), b"clean A")
        self.assertEqual(self.sums.read_text(), self.checks())


if __name__ == "__main__":
    unittest.main()
