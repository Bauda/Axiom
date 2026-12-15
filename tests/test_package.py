"""A successful source import alone cannot establish a usable distribution."""

import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from tools.package import EXAMPLES, smoke, verify, version


class Distribution(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = {
            "pyproject.toml": b'[project]\nname = "axiom-axc"\nversion = "1.2.3"\n',
            "axiom/driver.c": b"/* fixture */\n",
            **{"examples/" + case: b"" for case in EXAMPLES},
        }

    def test_stale_metadata(self):
        self.assertEqual(version(self.source), "1.2.3")
        with (
            patch("tools.package.invoke", return_value=b'["1.2.2","1.2.3"]'),
            self.assertRaisesRegex(ValueError, "stale"),
        ):
            smoke(self.source, self.root, "python", "axc")

    def test_missing_driver_or_extra_file(self):
        p = self.root / "axiom_axc-1.2.3-py3-none-any.whl"
        with zipfile.ZipFile(p, "w") as w:
            w.writestr("surprise", b"")
        with self.assertRaisesRegex(ValueError, "inventory"):
            verify(p, self.source)

    def test_wrong_driver_bytes(self):
        p = self.root / "axiom_axc-1.2.3-py3-none-any.whl"
        with zipfile.ZipFile(p, "w") as w:
            w.writestr("axiom/driver.c", b"")
            for name in ("RECORD", "METADATA", "entry_points.txt", "WHEEL", "top_level.txt"):
                w.writestr("axiom_axc-1.2.3.dist-info/" + name, b"")
        with self.assertRaisesRegex(ValueError, "source mismatch"):
            verify(p, self.source)
