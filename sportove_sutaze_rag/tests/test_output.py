"""Regresie pre inline <think>, osamelé </think> a oddelené API pole."""

import json
import unittest
from unittest.mock import patch
from sport_rag.answer import generate_answer
from sport_rag.config import Settings
from sport_rag.knowledge import read_index
from sport_rag.ollama_client import OllamaClient, OllamaError
from sport_rag.output import clean_model_response, final_answer_text
from test_core import PROJECT
from test_qa_repair import ScriptedModel, pdf_hit, member_hit


class OutputTests(unittest.TestCase):
    def test_orphan_closing_tag_keeps_only_final_text(self):
        answer = "Adam_Novak je členom tímu FK_Mesto [S1]."
        raw = "INTERNAL_PREFIX [S99]\n</think>\n\n" + answer
        self.assertEqual(final_answer_text(raw), answer)
        self.assertEqual(clean_model_response(raw), answer)

    def test_paired_nested_and_unfinished_blocks(self):
        for raw, expected in [
            ("<think>INTERNAL</think>Odpoveď [S1]", "Odpoveď [S1]"),
            ("<think>A<think>B</think>C</think>Odpoveď [S1]", "Odpoveď [S1]"),
            ("<think>A</think><THINK>B</THINK>Odpoveď [S1]", "Odpoveď [S1]"),
            ("<think>UNFINISHED [S1]", ""),
            ("Odpoveď [S1]<think>UNFINISHED", "Odpoveď [S1]"),
            ("Obyčajná odpoveď [S1]", "Obyčajná odpoveď [S1]"),
        ]:
            with self.subTest(raw=raw):
                self.assertEqual(final_answer_text(raw), expected)
                self.assertEqual(clean_model_response(clean_model_response(raw)), expected)

    def test_thinking_inside_json_answer_preserves_envelope(self):
        for prefix in ["<think>INTERNAL</think>", "INTERNAL </think>"]:
            payload = {"answer": prefix + "Odpoveď [S1]", "sources": ["S1"], "insufficient_evidence": False}
            for raw in [json.dumps(payload), "```json\n" + json.dumps(payload) + "\n```"]:
                result = json.loads(clean_model_response(raw))
                self.assertEqual(result["answer"], "Odpoveď [S1]")
                self.assertEqual(result["sources"], ["S1"])

    def test_actual_stz_response_uses_only_final_citations(self):
        question = "Kedy sa začína a končí tenisová sezóna podľa Súťažného poriadku STZ?"
        hits = read_index(PROJECT).search(question, Settings(), mode="lexical")
        answer = "Tenisová sezóna sa začína 1. októbra predchádzajúceho roka a končí 30. septembra kalendárneho roku [S1]."
        model = ScriptedModel(["INTERNAL_PREFIX [S99] </think>\n" + answer])
        result = generate_answer(question, hits, Settings(), model)
        self.assertEqual(result["answer"], answer)
        self.assertEqual(result["sources"], ["S1"])
        self.assertEqual(len(model.calls), 1)

    def test_only_thinking_is_rejected_and_not_exported(self):
        model = ScriptedModel(["<think>INTERNAL_PREFIX [S1]</think>"])
        with self.assertRaises(OllamaError) as caught:
            generate_answer("Aký je hrací čas futbalu?", [pdf_hit()], Settings(), model)
        self.assertEqual(len(model.calls), 2)
        self.assertTrue(all(item["response"] == "" for item in caught.exception.diagnostics["outputs"]))

    def test_thinking_cannot_satisfy_membership_value_check(self):
        model = ScriptedModel(["INTERNAL Team_B </think>Person_A je členom Wrong_Team [S1]."])
        result = generate_answer("V ktorom tíme je Person_A?", [member_hit()], Settings(), model)
        self.assertEqual(result["answer_method"], "ontology_facts")
        self.assertIn("Team_B", result["answer"])
        self.assertNotIn("Wrong_Team", result["answer"])

    def test_correct_member_after_thinking_keeps_school_example_label(self):
        model = ScriptedModel(["INTERNAL_PREFIX </think>Person_A je členom tímu Team_B [S1]."])
        result = generate_answer("V ktorom tíme je Person_A?", [member_hit()], Settings(), model)
        self.assertIn("Team_B [S1]", result["answer"])
        self.assertIn("fiktívny školský príklad", result["answer"])
        self.assertNotIn("INTERNAL_PREFIX", result["answer"])

    def test_separate_thinking_is_never_used_as_final_answer(self):
        client = OllamaClient()
        with patch.object(client, "request", return_value={"message": {"thinking": "INTERNAL", "content": ""}}):
            with self.assertRaises(OllamaError):
                client.chat("qwen3:4b", [], None, Settings())


if __name__ == "__main__":
    unittest.main()
