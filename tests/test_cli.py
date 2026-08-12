import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from inimerge import run


class CliTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.base = self.root / "base.ini"
        self.base.write_text("[db]\nhost = localhost\nport = 5432\n", encoding="utf-8")
        self.local = self.root / "local.ini"
        self.local.write_text("[db]\nhost = db.internal\n", encoding="utf-8")

    def call(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = run(argv)
        return code, out.getvalue(), err.getvalue()

    def test_writes_merged_file(self):
        target = self.root / "merged.ini"
        code, out, err = self.call([str(self.base), str(self.local), "--out", str(target)])
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertIn("host = db.internal", target.read_text(encoding="utf-8"))
        self.assertIn("1 override(s)", err)

    def test_stdout_when_no_out(self):
        code, out, _ = self.call([str(self.base), str(self.local), "--quiet"])
        self.assertEqual(code, 0)
        self.assertEqual(out, "[db]\nhost = db.internal\nport = 5432\n")

    def test_dry_run_skips_files(self):
        target = self.root / "merged.ini"
        report = self.root / "report.csv"
        code, _, err = self.call(
            [str(self.base), "--out", str(target), "--report", str(report), "--dry-run"]
        )
        self.assertEqual(code, 0)
        self.assertFalse(target.exists())
        self.assertFalse(report.exists())
        self.assertIn("merged 1 layer(s)", err)

    def test_missing_layer_exits_two(self):
        code, _, err = self.call([str(self.root / "absent.ini")])
        self.assertEqual(code, 2)
        self.assertIn("absent.ini", err)


if __name__ == "__main__":
    unittest.main()
