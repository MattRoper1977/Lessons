import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import centre
from revisions import revision


class HealthTests(unittest.TestCase):
    def test_resource_fingerprints(self):
        row = dict(resource_id="a" * 64, title="Synthetic test")
        result = centre.catalogue_fingerprints([row])
        self.assertEqual(result, centre.catalogue_fingerprints([dict(reversed(list(row.items())))]))
        self.assertNotIn("Synthetic", json.dumps(result))
        self.assertNotEqual(result, centre.catalogue_fingerprints([dict(row, title="Change")]))
        with self.assertRaises(ValueError):
            centre.catalogue_fingerprints([row, row])

    def test_publisher_pins(self):
        sha = "e" * 40
        self.assertEqual(revision("site", "uses: repo/education-publication.yml@" + sha
                                  + "\nbuilder_ref: " + sha), sha)
        self.assertEqual(revision("apps", "ref: $" + "{{ github.repository == 'MattRoper1977/Matt-s-Apps-'"
                                  + " && github.sha || '" + sha + "' }}"), sha)
        with self.assertRaises(ValueError):
            revision("site", "builder_ref: main")

    def test_route_handling(self):
        self.assertEqual(centre.target("/Lessons/Q/index.html", "../a%20b.html?x#test"), "/Lessons/a b.html")
        self.assertIsNone(centre.target("/", "//example.org/unknown"))
        self.assertEqual(centre.resolve("/a/", {"/a/index.html": 1}), "/a/index.html")
        self.assertIsNone(centre.resolve("/A/", {"/a/index.html": 1}))

    def test_only_byte_identical(self):
        self.assertEqual(centre.duplicates({"a": (8, "a"), "b": (8, "b"), "c": (8, "a")}),
                         [(8, ["a", "c"])])

    def test_staged_failures(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            registry = {"trees": {}}
            for key in centre.PREFIXES:
                name = "education-" + key
                (root / name).mkdir()
                body = '<meta name="viewport"><a href="/gone">gone</a>'
                (root / name / "index.html").write_text(body)
                registry["trees"][name] = {"index.html": hashlib.sha256(body.encode()).hexdigest()}
            issues = set()
            files, sizes, _, drift = centre.summarise(root, registry, issues)
            self.assertFalse(drift)
            self.assertGreater(sizes["lessons"], 0)
            self.assertEqual(centre.inspect_pages(files, issues)["Local references"], 3)
            self.assertEqual(len(issues), 3)
            shadow = root / "education-site/Lessons/index.html"
            shadow.parent.mkdir()
            shadow.write_text("old forwarder")
            registry["trees"]["education-site"]["Lessons/index.html"] = centre.fingerprint(shadow)
            merged, totals, _, drift = centre.summarise(root, registry, issues)
            self.assertEqual(merged["/Lessons/index.html"], root / "education-lessons/index.html")
            self.assertFalse(drift)
            self.assertGreater(totals["site"], totals["lessons"])
            self.assertTrue(any(row[0] == "Overlapping route" for row in issues))
            registry["trees"]["education-site"]["index.html"] = "0" * 64
            self.assertTrue(centre.summarise(root, registry, issues)[3])

    def test_archived_members_and_search(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "tools/catalogue").mkdir(parents=True)
            (root / "tools/catalogue/PUBLICATION_ARCHIVE.json").write_text(
                json.dumps({"base": "https://example.org/", "files": {"a b.pdf": "x"}}))
            (root / "resources.json").write_text(json.dumps([{"file": "a b.pdf",
                "files": [{"path": "a b.pdf", "download": "https://example.org/a%20b.pdf"}]}]))
            (root / "index.json").write_text(json.dumps({"entries": [{"route": "/Lessons/a%20b.pdf"}]}))
            files = {"/Lessons/resources.json": root / "resources.json",
                     "/data/mbm-search-index.json": root / "index.json",
                     "/data/mbm-unified-search.json": root / "index.json"}
            issues = set()
            self.assertEqual(centre.catalogue(root, files, issues)["Archived primary downloads"], 1)
            self.assertEqual(len(issues), 2)
            self.assertTrue(all(x[0] == "Search" for x in issues))

    def test_report_escaping(self):
        with tempfile.TemporaryDirectory() as d:
            result = dict(published_bytes={"lessons": 801000000}, reserve_mb=200, build="success",
                          issues=[["Review", "<script>", "path"]], counts={}, sources={}, largest=[],
                          duplicates=[], extensions=[], time="today")
            centre.write(result, Path(d))
            doc = (Path(d) / "index.html").read_text()
            self.assertNotIn("<script>", doc)
            self.assertIn("Above the working budget", doc)
