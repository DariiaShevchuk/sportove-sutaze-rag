"""Regresie prenosu kontextu a zmeny formátu. Výstupy LLM sú simulované."""

import json
import unittest
from sport_rag.answer import generate_answer, NO_EVIDENCE
from sport_rag.config import Settings
from sport_rag.knowledge import read_index
from sport_rag.ollama_client import OllamaError
from test_core import PROJECT
from test_qa_repair import ScriptedModel, pdf_hit, response


class GenerationPromptTests(unittest.TestCase):
    def test_actual_stz_passage_is_sent_as_readable_evidence_before_question(self):
        question = "Kedy sa začína a končí tenisová sezóna podľa Súťažného poriadku STZ?"
        hits = read_index(PROJECT).search(question, Settings(), mode="lexical")
        answer = "Tenisová sezóna sa začína 1. októbra predchádzajúceho a končí 30. septembra kalendárneho roku. [S1]"
        model = ScriptedModel([answer])
        result = generate_answer(question, hits, Settings(), model)
        self.assertEqual(result["answer"], answer)
        self.assertEqual(result["generation_format"], "text")
        self.assertIsNone(model.calls[0]["schema"])
        prompt = model.calls[0]["messages"][-1]["content"]
        self.assertIn(hits[0]["chunk"]["text"], prompt)
        self.assertIn("Začína sa 1.", prompt)
        self.assertIn("októbra predchádzajúceho", prompt)
        self.assertIn("30. septembra", prompt)
        self.assertLess(prompt.index(hits[0]["chunk"]["text"]), prompt.index("OTÁZKA:\n"))
        self.assertEqual(prompt.count(question), 1)
        self.assertTrue(prompt.endswith("ODPOVEĎ:"))

    def test_echo_retry_starts_fresh_and_changes_output_format(self):
        question = "Aký je hrací čas futbalu?"
        invalid = response(question)
        model = ScriptedModel([invalid, response("Dva polčasy po 45 minút. [S1]")])
        result = generate_answer(question, [pdf_hit()], Settings(), model)
        first, second = model.calls
        self.assertIsNone(first["schema"])
        self.assertIsInstance(second["schema"], dict)
        self.assertEqual([item["role"] for item in second["messages"]], ["system", "user"])
        self.assertIn("\"required\"", second["messages"][0]["content"])
        self.assertNotIn(json.dumps(invalid), second["messages"][-1]["content"])
        self.assertIn(pdf_hit()["chunk"]["text"], second["messages"][-1]["content"])
        self.assertEqual(result["generation_attempts"], 2)

    def test_plain_abstention_does_not_create_fabricated_answer(self):
        model = ScriptedModel([NO_EVIDENCE])
        result = generate_answer("Aká je cena vstupenky?", [pdf_hit()], Settings(), model)
        self.assertTrue(result["insufficient_evidence"])
        self.assertEqual(result["sources"], [])
        self.assertEqual(len(model.calls), 0)
        self.assertFalse(result["generation_called"])

    def test_plain_unknown_source_is_rejected_with_diagnostics(self):
        model = ScriptedModel(["Dva polčasy po 45 minút. [S99]"])
        with self.assertRaises(OllamaError) as caught:
            generate_answer("Aký je hrací čas futbalu?", [pdf_hit()], Settings(), model)
        details = caught.exception.diagnostics
        self.assertEqual(details["provided_sources"], ["S1"])
        self.assertEqual(len(details["outputs"]), 2)
        self.assertIn("S99", details["outputs"][0]["response"])

    def test_plain_echo_with_answer_prefix_is_still_rejected(self):
        question = "Aký je hrací čas futbalu?"
        model = ScriptedModel(["Odpoveď: " + question + " [S1]"])
        with self.assertRaisesRegex(OllamaError, "zopakoval otázku") as caught:
            generate_answer(question, [pdf_hit()], Settings(), model)
        self.assertEqual(caught.exception.diagnostics["model"], Settings().generation_model)

    def test_connection_failure_is_not_retried_as_content_repair(self):
        class Offline:
            calls = 0
            def chat(self, *args):
                self.calls += 1
                raise OllamaError("Ollama neodpovedá")
        model = Offline()
        with self.assertRaisesRegex(OllamaError, "neodpovedá"):
            generate_answer("Aký je hrací čas?", [pdf_hit()], Settings(), model)
        self.assertEqual(model.calls, 1)


if __name__ == "__main__":
    unittest.main()
