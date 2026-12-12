import csv
import tempfile
import unittest
from pathlib import Path

from inimerge import MergeError, merge_documents, parse_document, render, write_report


class MergeTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def layer(self, name, text):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_parse_keeps_order(self):
        path = self.layer("base.ini", "; comment\nretries = 2\n[db]\nhost = localhost\nport = 5432\n")
        document = parse_document(path)
        self.assertEqual(document.order, ["", "db"])
        self.assertEqual(list(document.sections["db"]), ["host", "port"])

    def test_parse_rejects_missing_separator(self):
        path = self.layer("broken.ini", "[db]\nhost localhost\n")
        with self.assertRaises(MergeError):
            parse_document(path)

    def test_duplicate_key_in_layer_wins(self):
        path = self.layer("dup.ini", "[db]\nhost = first\nhost = second\n")
        document = parse_document(path)
        self.assertEqual(document.sections["db"]["host"], "second")
        result = merge_documents([document])
        self.assertEqual(result.overrides, [])

    def test_later_layer_overrides(self):
        base = parse_document(self.layer("base.ini", "[db]\nhost = localhost\nport = 5432\n"))
        local = parse_document(self.layer("local.ini", "[db]\nhost = db.internal\n"))
        result = merge_documents([base, local])
        self.assertEqual(result.sections["db"], {"host": "db.internal", "port": "5432"})
        self.assertEqual(result.overrides, ["db.host"])
        self.assertEqual(result.origins[("db", "host")], local.path)

    def test_render_round_trip(self):
        base = parse_document(self.layer("base.ini", "retries = 2\n[db]\nhost = localhost\n"))
        local = parse_document(self.layer("local.ini", "[cache]\nttl = 60\n"))
        text = render(merge_documents([base, local]))
        again = parse_document(self.layer("merged.ini", text))
        self.assertEqual(again.sections, base.sections | {"cache": {"ttl": "60"}})

    def test_report_rows(self):
        base = parse_document(self.layer("base.ini", "[db]\nhost = localhost\nport = 5432\n"))
        result = merge_documents([base])
        report = self.root / "report.csv"
        rows = write_report(report, result)
        self.assertEqual(rows, 2)
        with report.open(encoding="utf-8", newline="") as handle:
            records = list(csv.DictReader(handle))
        self.assertEqual(
            records[0],
            {"section": "db", "key": "host", "value": "localhost", "source": str(base.path)},
        )


if __name__ == "__main__":
    unittest.main()
