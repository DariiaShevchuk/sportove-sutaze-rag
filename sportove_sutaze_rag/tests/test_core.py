from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
import fitz
import numpy as np
from sport_rag.config import Settings
from sport_rag.knowledge import build_index, read_index, fingerprint, mentioned_sports, fold
from sport_rag.ollama_client import OllamaError, normalize_vectors
from sport_rag.answer import generate_answer, NO_EVIDENCE


PROJECT = Path(__file__).resolve().parents[1]


def fixture(root):
    (root / "data/pdf").mkdir(parents=True)
    (root / "data/ontology").mkdir()
    (root / "metadata").mkdir()
    pdf = fitz.open()
    pdf.new_page().insert_text((50, 70), "Basketball is played by two teams of five players. Each team has five players on court.")
    pdf.new_page().insert_text((50, 70), "Basketball playing time consists of quarters. The team with more points wins the game.")
    pdf.save(root / "data/pdf/basket.pdf")
    pdf.close()
    source = PROJECT / "data/ontology/Sportove_sutaze_WEB_simple.owl"
    (root / "data/ontology" / source.name).write_bytes(source.read_bytes())
    rows = [{"doc_id": "PDF01", "filename": "basket.pdf", "title": "Basketball rules", "sport": "Basketbal",
             "language": "en", "version": "test fixture", "source_url": "https://example.org/rules",
             "purpose_sk": "Testovací dokument."}]
    (root / "metadata/documents.json").write_text(json.dumps(rows), encoding="utf-8")


class ProtocolDouble:
    """Deterministická testovacia náhrada API, NIE skutočný embeddingový model."""
    digest = "test-digest"
    fail = False

    def model_digest(self, model):
        return self.digest

    def embed(self, model, texts):
        if self.fail:
            raise OllamaError("Simulované prerušenie API")
        return normalize_vectors([[1.0, 0.5 if "Basket" in text else 0.1, 0.25] for text in texts])


class CorpusTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        fixture(self.root)
        self.settings = replace(Settings(), chunk_size=700, chunk_overlap=100)

    def tearDown(self):
        self.temporary.cleanup()

    def test_pdf_pages_and_explicit_ontology_are_preserved(self):
        metadata = build_index(self.root, self.settings)
        index = read_index(self.root)
        self.assertEqual(metadata["pdf_pages"], 2)
        self.assertEqual(metadata["ontology_records"], 74)
        self.assertEqual({c["pdf_page"] for c in index.chunks if c["source_type"] == "pdf"}, {1, 2})
        hit = index.search("V ktorom tíme je Adam_Novak?", self.settings)[0]["chunk"]
        self.assertEqual(hit["id"], "ONTO01:Adam_Novak")
        self.assertIn("FK_Mesto", hit["text"])
        self.assertIn("fiktívny", hit["text"])

    def test_source_change_invalidates_fingerprint(self):
        build_index(self.root, self.settings)
        before = read_index(self.root).metadata["fingerprint"]
        path = self.root / "data/ontology/Sportove_sutaze_WEB_simple.owl"
        path.write_bytes(path.read_bytes() + b"\n")
        self.assertNotEqual(before, fingerprint(self.root, self.settings))

    def test_semantic_model_and_digest_must_match_index(self):
        client = ProtocolDouble()
        build_index(self.root, self.settings, client, semantic=True)
        index = read_index(self.root)
        self.assertTrue(index.search("basketball players", self.settings, client, mode="hybrid"))
        with self.assertRaisesRegex(OllamaError, "model sa zmenil"):
            index.search("players", replace(self.settings, embedding_model="other-model"), client, mode="hybrid")
        client.digest = "updated-digest"
        with self.assertRaisesRegex(OllamaError, "Verzia"):
            index.search("players", self.settings, client, mode="hybrid")

    def test_failed_embeddings_keep_previous_working_index(self):
        build_index(self.root, self.settings)
        before = (self.root / "data/index/index_meta.json").read_bytes()
        client = ProtocolDouble()
        client.fail = True
        with self.assertRaises(OllamaError):
            build_index(self.root, self.settings, client, semantic=True)
        self.assertEqual(before, (self.root / "data/index/index_meta.json").read_bytes())
        self.assertEqual(read_index(self.root).metadata["mode"], "lexical")

    def test_comparison_keeps_multiple_sports(self):
        self.assertEqual(mentioned_sports("Porovnaj futbalové a basketbalové ihrisko."), {"Futbal", "Basketbal"})
        self.assertEqual(mentioned_sports("V ktorom tíme je Adam Novak?"), set())

    def test_slovak_diacritics_keep_words_and_camelcase_identifiers(self):
        self.assertEqual(fold("Hrací čas"), "hraci cas")
        self.assertEqual(fold("PRAVIDLO 7 HRACÍ ČAS"), "pravidlo 7 hraci cas")
        self.assertEqual(fold("TenisovyTurnaj_2026"), "tenisovy turnaj 2026")


class CitationTests(unittest.TestCase):
    def setUp(self):
        self.settings = Settings()
        self.hits = [{"chunk": {"title": "Test", "pdf_page": 1, "source_type": "pdf", "version": "test", "text": "Dôkaz."}}]

    def client(self, response):
        class Double:
            selected_model = None
            def chat(instance, model, messages, schema, settings):
                instance.selected_model = model
                return json.dumps(response)
        return Double()

    def test_empty_context_does_not_call_model(self):
        result = generate_answer("Otázka", [], self.settings, None)
        self.assertEqual(result["answer"], NO_EVIDENCE)
        self.assertFalse(result["generation_called"])

    def test_unknown_citation_is_rejected(self):
        client = self.client({"answer": "Tvrdenie [S99]", "sources": ["S99"], "insufficient_evidence": False})
        with self.assertRaisesRegex(OllamaError, "citácie"):
            generate_answer("Otázka", self.hits, self.settings, client)

    def test_chosen_generation_model_and_valid_citation(self):
        client = self.client({"answer": "Tvrdenie [S1]", "sources": ["S1"], "insufficient_evidence": False})
        settings = replace(self.settings, generation_model="my-local-model")
        result = generate_answer("Otázka", self.hits, settings, client)
        self.assertEqual(client.selected_model, "my-local-model")
        self.assertEqual(result["sources"], ["S1"])

    def test_abstention_does_not_leak_fabricated_answer(self):
        client = self.client({"answer": "Vymyslená cena 10 EUR", "sources": [], "insufficient_evidence": True})
        result = generate_answer("Cena?", self.hits, self.settings, client)
        self.assertEqual(result["answer"], NO_EVIDENCE)


if __name__ == "__main__":
    unittest.main()
