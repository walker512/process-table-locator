import copy
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from reportlab.pdfgen.canvas import Canvas

import locator

HERE = Path(__file__).resolve().parent


class TestLocator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.directory = Path(cls.tmp.name)
        subprocess.run([sys.executable, HERE / "make_fixture.py"], cwd=cls.directory, check=True)
        cls.source = cls.directory / "process-fixture.pdf"
        cls.data = cls.source.read_bytes()
        cls.manifest = locator.inspect_bytes(cls.data)

    def test_all_three_pages_and_r2_conflict_retained(self):
        self.assertEqual(self.manifest["schema"], locator.EVIDENCE)
        for i, expected in enumerate(("2.00", "3.00", "4.00"), 1):
            citation = locator.locate(self.manifest, i, 1, 2, 3)
            self.assertEqual(citation["text"], expected)
            self.assertEqual(citation["bbox"], [315.0, 161.0, 405.0, 191.0])

    def test_original_units_and_model_separated(self):
        self.assertEqual(locator.locate(self.manifest, 2, 1, 2, 4)["text"], "bar")
        self.assertEqual(locator.locate(self.manifest, 2, 1, 3, 4)["text"], "kPa")
        self.assertEqual(locator.locate(self.manifest, 2, 1, 3, 1)["text"], "MOCK-B")

    def test_no_tables_and_no_text_layer_are_distinct(self):
        path = self.directory / "text-and-blank.pdf"
        canvas = Canvas(str(path))
        canvas.drawString(50, 50, "Not a table")
        canvas.showPage()
        canvas.showPage()
        canvas.save()
        evidence = locator.inspect_bytes(path.read_bytes())
        self.assertEqual([p["status"] for p in evidence["pages"]], ["no_supported_table", "no_text_layer"])

    def test_out_of_range_and_bool_refused(self):
        for address in ((True, 1, 2, 3), (0, 1, 2, 3), (4, 1, 2, 3), (1, 2, 2, 3)):
            with self.subTest(address=address), self.assertRaises(locator.CheckError):
                locator.locate(self.manifest, *address)

    def test_tamper_content_bbox_address_and_pdf(self):
        original = locator.locate(self.manifest, 2, 1, 2, 3)
        self.assertTrue(locator.verify(self.data, original)["verified"])
        for key, replacement in (("text", "99"), ("bbox", [0, 0, 1, 1]), ("parser", {})):
            modified = copy.deepcopy(original)
            modified[key] = replacement
            with self.subTest(key=key), self.assertRaises(locator.CheckError):
                locator.verify(self.data, modified)
        with self.assertRaisesRegex(locator.CheckError, "SHA-256"):
            locator.verify(self.data + b"\n", original)

    def test_cli_replay_and_reject_duplicate_keys(self):
        cite = subprocess.run([sys.executable, HERE / "locator.py", "cite", self.source,
                               "--page", "2", "--table", "1", "--row", "2", "--column", "3"],
                              capture_output=True, check=True)
        citation_file = self.directory / "citation.json"
        citation_file.write_bytes(cite.stdout)
        command = [sys.executable, HERE / "locator.py", "verify", self.source, citation_file]
        verified = subprocess.run(command, capture_output=True, check=True)
        self.assertTrue(json.loads(verified.stdout)["verified"])
        citation_file.write_bytes(cite.stdout.replace(b'"text":', b'"text":"duplicate","text":'))
        bad = subprocess.run(command, capture_output=True)
        self.assertEqual(bad.returncode, 2)
        self.assertIn(b"duplicate", bad.stderr)

    def test_non_pdf_bytes_and_parser_failure_are_controlled(self):
        for data in (b"not a PDF", b"%PDF-1.7\nNOT A VALID INPUT"):
            with self.assertRaises(locator.CheckError):
                locator.inspect_bytes(data)

    @unittest.skipUnless(os.name == "posix", "symlink test uses POSIX permissions")
    def test_symlink_is_not_followed(self):
        link = self.directory / "linked.pdf"
        link.symlink_to(self.source)
        with self.assertRaises(locator.CheckError):
            locator.read_file(link, locator.MAX_PDF)


if __name__ == "__main__":
    unittest.main()
