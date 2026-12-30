import io
import os
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bspharness.cli import main


class DoctorTests(unittest.TestCase):
    def run_doctor(self, *options):
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            result = main(["doctor", *map(str, options)])
        return result, output.getvalue()

    def test_lists_all_missing_tools_before_build(self):
        with tempfile.TemporaryDirectory() as empty, patch("bspharness.pipeline.build") as build:
            result, text = self.run_doctor("--qbsp-dir", empty, "--lighting-dir", empty)
            self.assertEqual(result, 1)
            for tool in ("qbsp", "vis", "light"):
                self.assertIn(f"FAIL {tool}", text)
            self.assertIn("--lighting-dir", text)
            build.assert_not_called()

    def test_missing_default_tools_suggest_one_install(self):
        with tempfile.TemporaryDirectory() as empty, patch("bspharness.pipeline.DEFAULT_TOOLS", Path(empty)):
            result, text = self.run_doctor()
            self.assertEqual(result, 1)
            self.assertEqual(text.count("python3 tools/bootstrap.py --toolchain plus"), 1)

    def test_split_paths_and_failed_build(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for folder, name in (("geometry", "qbsp"), ("lighting", "vis"), ("lighting", "light")):
                path = root/folder/(name + (".exe" if os.name == "nt" else ""))
                path.parent.mkdir(exist_ok=True)
                path.touch(mode=0o755)
            with patch("bspharness.pipeline.build", side_effect=ValueError("light exited 2")), \
                    patch("bspharness.doctor.OUTPUT", root/"out"):
                result, text = self.run_doctor("--qbsp-dir", root/"geometry", "--lighting-dir", root/"lighting")
            self.assertEqual(result, 1)
            self.assertIn("light exited 2", text)
            self.assertNotIn("PASS", text)
            self.assertTrue(list((root/"out").glob("doctor-*/room.map")))

    @unittest.skipUnless(os.environ.get("BSPHARNESS_INTEGRATION") == "1", "requires compiler tools")
    def test_real_compile(self):
        result, text = self.run_doctor()
        self.assertEqual(result, 0, text)
        self.assertIn("PASS", text)
