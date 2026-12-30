"""Pure unit tests: no model, database or PDF required."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ingestion import CHUNK_SIZE, OVERLAP, markdown_units, normalize, split_text


class ChunkingTests(unittest.TestCase):
    def test_short(self):
        self.assertEqual(list(split_text("texto")), [(0, 5, "texto")])

    def test_empty(self):
        self.assertEqual(list(split_text("   ")), [])

    def test_overlap_offsets_and_coverage(self):
        text = " ".join(f"palavra{i}" for i in range(600))
        chunks = list(split_text(text))
        self.assertGreater(len(chunks), 1)
        self.assertEqual(chunks[0][0], 0)
        self.assertEqual(chunks[-1][1], len(text))
        for start, end, content in chunks:
            self.assertEqual(content, text[start:end])
            self.assertLessEqual(len(content), CHUNK_SIZE)
        for previous, following in zip(chunks, chunks[1:]):
            self.assertEqual(previous[1] - following[0], OVERLAP)
            self.assertGreater(following[0], previous[0])

    def test_long_word(self):
        text = "x" * 4000
        chunks = list(split_text(text))
        self.assertEqual(chunks[-1][1], len(text))
        self.assertTrue(all(len(c[2]) <= CHUNK_SIZE for c in chunks))

    def test_sections(self):
        units = list(markdown_units("# Manual\n\n## §1 Dados\nabc\n## §2 Regras\ndef"))
        self.assertEqual([x[0] for x in units], ["Cabeçalho", "§1 Dados", "§2 Regras"])
        self.assertIn("abc", units[1][1])
        self.assertNotIn("def", units[1][1])

    def test_normalize(self):
        self.assertEqual(normalize("  Ola\u0301\r\nA\u00a0B\x00  "), "Olá\nA B")


if __name__ == "__main__":
    unittest.main(verbosity=2)
