"""Pozitívne aj negatívne regresie cien a výnimiek. LLM je simulovaná."""

from datetime import date
import json
import unittest
from unittest.mock import patch
from sport_rag.answer import generate_answer, NO_EVIDENCE
from sport_rag.config import Settings
from sport_rag.grounding import price_evidence, related_rule_evidence
from sport_rag.knowledge import read_index
from sport_rag.ollama_client import OllamaClient
from test_core import PROJECT
from test_qa_repair import ScriptedModel, response


QUESTION = "Ako sa vyhráva set vo volejbale podľa pravidiel 2025–2028?"


def hit(text, name="Pravidlá", identifier="PDF01:p0001:c000"):
    return {"chunk": {"id": identifier, "doc_id": identifier.split(":")[0], "title": name,
                      "source_type": "pdf", "pdf_page": 1, "version": "test", "sport": "Test",
                      "text": text}}


class GroundingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = read_index(PROJECT)
        cls.rules = cls.index.search(QUESTION, Settings(), mode="lexical")

    def test_actual_ticket_question_rejects_fabricated_price_before_model(self):
        question = "Aká je dnes cena vstupenky na zápas BK_Univerzita?"
        hits = self.index.search(question, Settings(), mode="lexical")
        model = ScriptedModel([response("Dnes cena vstupenky je 16 €", ["S1"])])
        result = generate_answer(question, hits, Settings(), model)
        self.assertEqual(result["answer"], NO_EVIDENCE)
        self.assertFalse(result["generation_called"])
        self.assertEqual(model.calls, [])

    def test_other_team_price_and_player_age_are_not_ticket_evidence(self):
        hits = [hit("BK_Univerzita je fiktívny školský tím. Adam_Novak má 16 rokov."),
                hit("Cena vstupenky na zápas Iny_Tim je 16 EUR.", identifier="PDF02:p0001:c000")]
        # Exact entity record, as produced by the OWL index.
        hits[0]["chunk"].update(source_type="ontology", entity_type="NamedIndividual", record_id="ONTO01:BK_Univerzita")
        model = ScriptedModel(["Cena je 16 € [S1]."])
        result = generate_answer("Aká je cena vstupenky na zápas BK_Univerzita?", hits, Settings(), model)
        self.assertEqual(result["answer"], NO_EVIDENCE)
        self.assertFalse(model.calls)

    def test_documented_price_is_allowed(self):
        model = ScriptedModel(["Cena vstupenky je 18 EUR [S1]."])
        result = generate_answer("Aká je cena vstupenky podľa dokumentu?",
                                 [hit("Cena vstupenky na podujatie je 18 EUR.")], Settings(), model)
        self.assertEqual(result["answer_method"], "llm")
        self.assertIn("18 EUR", result["answer"])
        self.assertEqual(len(model.calls), 1)

    def test_wrong_amount_or_currency_uses_actual_source_value(self):
        for value in ["18", "23"]:
            for wrong in ["Cena je 16 EUR [S1].", f"Cena je {value} USD [S1]."]:
                result = generate_answer("Aká je cena vstupenky podľa dokumentu?",
                    [hit(f"Cena vstupenky na podujatie je {value} EUR.")], Settings(), ScriptedModel([wrong]))
                self.assertEqual(result["answer_method"], "source_extract")
                self.assertIn(value + " EUR", result["answer"])
                self.assertNotIn("16 EUR", result["answer"])
                self.assertNotIn("USD", result["answer"])

    def test_today_price_requires_matching_explicit_date(self):
        context = [{"source_id": "S1", "text": "Cena vstupenky je 18 EUR, platí 2026-12-13."}]
        self.assertFalse(price_evidence("Aká je dnes cena vstupenky?", context, as_of=date(2026, 12, 14)))
        context[0]["text"] = "Cena vstupenky je 18 EUR, platí 14. 12. 2026."
        self.assertTrue(price_evidence("Aká je dnes cena vstupenky?", context, as_of=date(2026, 12, 14)))

    def test_actual_incomplete_volleyball_answer_includes_both_source_rules(self):
        model = ScriptedModel([response("Set sa hrá do 25 bodov s rozdielom dvoch bodov.")])
        result = generate_answer(QUESTION, self.rules, Settings(), model)
        self.assertEqual(result["answer_method"], "source_extract")
        self.assertIn("25 bodov", result["answer"])
        self.assertIn("15 bodov", result["answer"])
        self.assertIn("6.3.2", result["answer"])
        self.assertIn("2 bodov", result["answer"])
        self.assertEqual(result["sources"], ["S1"])

    def test_rule_values_and_article_ids_are_read_from_source(self):
        text = ("8.4 VÍŤAZSTVO V SETE\nVíťazstvo v sete okrem rozhodujúceho 5. setu "
                "dosiahne tím s 21 bodmi a náskokom dvoch bodov. (8.9)\n\n"
                "8.9 Rozhodujúci piaty set sa hrá do 11 bodov s minimálnym rozdielom 2 bodov.")
        result = generate_answer(QUESTION, [hit(text)], Settings(),
                                 ScriptedModel(["Set sa hrá do 21 bodov s rozdielom dvoch bodov. [S1]"]))
        self.assertEqual(result["answer_method"], "source_extract")
        self.assertIn("21 bodmi", result["answer"])
        self.assertIn("11 bodov", result["answer"])
        self.assertNotIn("25 bodov", result["answer"])
        self.assertNotIn("15 bodov", result["answer"])

    def test_complete_rule_answer_stays_generated_and_gets_visible_citation(self):
        answer = "Bežný set sa hrá do 25 bodov s rozdielom dvoch bodov. Piaty set sa hrá do 15 bodov, tiež s rozdielom dvoch bodov."
        result = generate_answer(QUESTION, self.rules, Settings(), ScriptedModel([response(answer)]))
        self.assertEqual(result["answer_method"], "llm")
        self.assertTrue(result["answer"].endswith("[S1]"))

    def test_serving_question_is_not_replaced_by_set_winning_rule(self):
        context = [{"source_id": f"S{i}", "kind": hit["chunk"]["source_type"], "title": hit["chunk"]["title"],
                    "doc_id": hit["chunk"]["doc_id"], "text": hit["chunk"]["text"]}
                   for i, hit in enumerate(self.rules, 1)]
        self.assertFalse(related_rule_evidence("Ako sa podáva vo volejbalovom sete?", context))

    def test_long_unmarked_output_is_not_displayed_as_finished_rule_answer(self):
        result = generate_answer(QUESTION, self.rules, Settings(), ScriptedModel(["INTERNAL " * 250 + "[S1]"]))
        self.assertEqual(result["answer_method"], "source_extract")
        self.assertNotIn("INTERNAL", result["answer"])
        self.assertIn("15 bodov", result["answer"])

    def test_truncated_ollama_output_uses_verified_rule_extract(self):
        client = OllamaClient()
        raw = {"done": True, "done_reason": "length", "message": {"content": "INTERNAL [S1]"}}
        with patch.object(client, "request", return_value=raw) as request:
            result = generate_answer(QUESTION, self.rules, Settings(), client)
        self.assertEqual(result["answer_method"], "source_extract")
        self.assertIn("15 bodov", result["answer"])
        self.assertNotIn("INTERNAL", result["answer"])
        self.assertEqual(request.call_count, 1)


if __name__ == "__main__":
    unittest.main()
