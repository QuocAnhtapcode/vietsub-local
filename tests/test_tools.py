"""Fetching tools. Files come from a temporary folder, not from the network."""

import contextlib
import hashlib
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import helpers  # noqa: F401

import tools


class ToolTests(unittest.TestCase):
    def test_files_are_checked_before_anything_is_installed(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            home = Path(tmp) / "app"
            home.mkdir()
            archive, font = Path(tmp) / "a.zip", Path(tmp) / "b.ttf"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("run.exe", "x")
            font.write_bytes(b"font")

            def item(path, sha256=None):
                right = hashlib.sha256(path.read_bytes()).hexdigest()
                return tools.Download("x", path.as_uri(), sha256 or right, home / "here")

            with patch.object(tools, "HOME", home), patch.object(tools.time, "sleep"):
                with self.assertRaises(RuntimeError):
                    tools.install([item(archive), item(font, "0" * 64)])
                self.assertFalse((home / "here").exists())
                tools.install([item(archive), item(font)])
            self.assertEqual((home / "here/run.exe").read_text(), "x")
            self.assertEqual((home / "here/b.ttf").read_bytes(), b"font")
            self.assertEqual(list((home / "tools").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
