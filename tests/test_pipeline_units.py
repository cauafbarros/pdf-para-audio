"""Testes unitários de extração, limpeza e segmentação de texto."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "exemplos"))

from gerar_exemplo import create_sample_pdf  # noqa: E402
from pdf_para_audio.chunker import chunk_text  # noqa: E402
from pdf_para_audio.cleaner import clean_block_text, clean_document  # noqa: E402
from pdf_para_audio.extractor import extract_pdf, parse_page_selection  # noqa: E402


class PipelineUnitTests(unittest.TestCase):
    def test_parse_page_selection(self) -> None:
        self.assertEqual(parse_page_selection("1,3,5-6", 10), [1, 3, 5, 6])
        self.assertEqual(parse_page_selection(None, 3), [1, 2, 3])
        with self.assertRaises(ValueError):
            parse_page_selection("1-12", 5)

    def test_clean_block_hyphenation_and_urls(self) -> None:
        raw = (
            "Este é um exem-\n"
            "plo de leitura [12] disponível em "
            "https://portal.universidade.br/caminho/muito/grande/artigo.pdf."
        )
        cleaned = clean_block_text(raw)
        self.assertIn("exemplo de leitura", cleaned)
        self.assertNotIn("[12]", cleaned)
        self.assertIn("link em portal.universidade.br.", cleaned)

    def test_sample_pdf_headers_and_footers_removed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = create_sample_pdf(Path(tmp) / "sample.pdf")
            doc = extract_pdf(pdf_path)
            cleaned = clean_document(doc)

            self.assertNotIn("Apostila de Demonstração", cleaned)
            self.assertNotIn("Página 1 de 3", cleaned)
            self.assertNotIn("Página 2 de 3", cleaned)
            self.assertIn("transformação automática", cleaned)
            self.assertIn("protótipo funcionou perfeitamente!", cleaned)

            chunks = chunk_text(cleaned, max_chars=250)
            self.assertGreaterEqual(len(chunks), 2)
            for ch in chunks:
                self.assertLessEqual(len(ch.text), 250)


if __name__ == "__main__":
    unittest.main()
