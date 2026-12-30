"""Profile unit tests independent of database, models and historical PDFs."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))
sys.path.insert(0, "/app")
from ingestion import load_manifest, prepare

ROOT = Path("/app") if Path("/app/docs/manifest.json").is_file() else Path(__file__).resolve().parents[1]

class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        docs = self.root / "docs"
        docs.mkdir()
        shutil.copy(ROOT / "docs" / "manifest.json", docs)
        for file in (ROOT / "docs").glob("LAB-*.md"):
            shutil.copy(file, docs)

    def test_synthetic_without_historical_manifest(self):
        entries = load_manifest(self.root, "synthetic")
        self.assertEqual(len(entries), 11)
        self.assertTrue(all(e["type"] == "synthetic" for e,_ in entries))
        self.assertEqual(sum(len(x[4]) for x in prepare(self.root, "synthetic")), 47)

    def test_default_full_requires_historical_manifest(self):
        with self.assertRaises(FileNotFoundError):
            load_manifest(self.root)

    def test_full_requires_original_pdf(self):
        shutil.copy(ROOT / "docs" / "manifest_historical.json", self.root / "docs")
        with self.assertRaises(FileNotFoundError):
            load_manifest(self.root, "full")
        self.assertEqual(len(load_manifest(self.root, "synthetic")), 11)

    def test_invalid_profile(self):
        with self.assertRaises(ValueError):
            load_manifest(self.root, "unknown")

if __name__ == "__main__":
    unittest.main(verbosity=2)
