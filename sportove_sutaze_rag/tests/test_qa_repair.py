"""Regresné testy opakovania otázky a použitia explicitných údajov OWL.

Generovanie je tu zámerne simulované. Testy nepredstierajú meranie Qwen.
"""

from dataclasses import replace
import json
import unittest
import numpy as np
from sport_rag.answer import generate_answer, NO_EVIDENCE
from sport_rag.config import Settings
from sport_rag.facts import explicit_fact_answer
from sport_rag.knowledge import Retriever
from sport_rag.ollama_client import OllamaError
from sport_rag.ontology import read_ontology
from test_core import PROJECT


def member_hit(subject="Person_A", team="Team_B"):
    return {"chunk": {"id": "ONTO01:" + subject, "record_id": "ONTO01:" + subject,
                      "doc_id": "ONTO01", "title": "Ontológia: " + subject,
                      "source_type": "ontology", "entity_type": "NamedIndividual",
                      "version": "test", "sport": "Ontológia", "pdf_page": None,
                      "text": f"{subject} - jeClenomTimu - {team}."}}


def pdf_hit():
    return {"chunk": {"id": "PDF01:p0001:c000", "doc_id": "PDF01", "title": "Pravidlá",
                      "source_type": "pdf", "version": "test", "sport": "Futbal", "pdf_page": 1,
                      "text": "Stretnutie trvá dva polčasy po 45 minút."}}


class ScriptedModel:
    def __init__(self, outputs):
        self.outputs = outputs
        self.calls = []

    def chat(self, model, messages, schema, settings):
        self.calls.append({"model": model, "messages": list(messages), "schema": schema})
        output = self.outputs[min(len(self.calls) - 1, len(self.outputs) - 1)]
        return output if isinstance(output, str) else json.dumps(output)


def response(answer, sources=None, insufficient=False):
    return {"answer": answer, "sources": ["S1"] if sources is None else sources,
            "insufficient_evidence": insufficient}


class AnswerRepairTests(unittest.TestCase):
    def test_pdf_echo_is_retried_with_corrective_instruction(self):
        question = "Aký je hrací čas futbalu?"
        model = ScriptedModel([response(question), response("Dva polčasy po 45 minút. [S1]")])
        result = generate_answer(question, [pdf_hit()], Settings(), model)
        self.assertEqual(len(model.calls), 2)
        self.assertIn("Oprav výstup", model.calls[1]["messages"][-1]["content"])
        self.assertIn("45 minút", result["answer"])
        self.assertEqual(result["answer_method"], "llm")

    def test_second_echo_is_rejected(self):
        question = "Aký je hrací čas futbalu?"
        model = ScriptedModel([response(question + " [S1]")])
        with self.assertRaisesRegex(OllamaError, "zopakoval otázku"):
            generate_answer(question, [pdf_hit()], Settings(), model)
        self.assertEqual(len(model.calls), 2)

    def test_member_answer_comes_from_retrieved_value_and_real_source_label(self):
        question = "V ktorom tíme je Person_A?"
        model = ScriptedModel([response(question, ["S2"])])
        result = generate_answer(question, [pdf_hit(), member_hit()], Settings(), model)
        self.assertIn("Team_B", result["answer"])
        self.assertIn("fiktívny", result["answer"])
        self.assertEqual(result["sources"], ["S2"])
        self.assertEqual(result["answer_method"], "ontology_facts")

    def test_changing_source_fact_changes_answer_without_question_templates(self):
        question = "Do akého tímu patrí Person_A?"
        first = generate_answer(question, [member_hit(team="First_Team")], Settings(),
                                ScriptedModel([response(question)]))
        second = generate_answer(question, [member_hit(team="Changed_Team")], Settings(),
                                 ScriptedModel([response(question)]))
        self.assertIn("First_Team", first["answer"])
        self.assertIn("Changed_Team", second["answer"])
        self.assertNotIn("First_Team", second["answer"])

    def test_incorrect_member_value_is_replaced_by_explicit_fact(self):
        result = generate_answer("V ktorom tíme je Person_A?", [member_hit()], Settings(),
                                 ScriptedModel([response("Person_A je členom Wrong_Team. [S1]")]))
        self.assertIn("Team_B", result["answer"])
        self.assertNotIn("Wrong_Team", result["answer"])

    def test_abstention_on_known_member_uses_explicit_evidence(self):
        result = generate_answer("V ktorom tíme je Person_A?", [member_hit()], Settings(),
                                 ScriptedModel([response("Neviem", [], True)]))
        self.assertIn("Team_B", result["answer"])
        self.assertFalse(result["insufficient_evidence"])

    def test_missing_goals_preserves_abstention(self):
        question = "Koľko gólov včera strelil Person_A za Team_B?"
        self.assertIsNone(explicit_fact_answer(question, [member_hit()]))
        result = generate_answer(question, [member_hit()], Settings(),
                                 ScriptedModel([response("Neviem", [], True)]))
        self.assertEqual(result["answer"], NO_EVIDENCE)
        self.assertTrue(result["insufficient_evidence"])

    def test_ontology_fact_outside_context_budget_is_not_used(self):
        question = "V ktorom tíme je Person_A?"
        hit = member_hit()
        hit["chunk"]["text"] = "Dlhý opis. " * 500 + "\n" + hit["chunk"]["text"]
        model = ScriptedModel([response(question)])
        with self.assertRaisesRegex(OllamaError, "zopakoval otázku"):
            generate_answer(question, [pdf_hit(), hit], replace(Settings(), context_characters=2000), model)
        self.assertEqual(len(model.calls), 2)

    def test_negative_or_historical_membership_is_not_inferred(self):
        for question in ["V ktorom tíme nie je Person_A?", "V ktorom tíme bol Person_A vlani?"]:
            self.assertIsNone(explicit_fact_answer(question, [member_hit()]))

    def test_real_ontology_member_and_venue_after_echo(self):
        records, _ = read_ontology(PROJECT / "data/ontology/Sportove_sutaze_WEB_simple.owl")
        for question, identifier, expected in [
            ("V ktorom tíme je Adam_Novak podľa našej ontológie?", "Adam_Novak", "FK_Mesto"),
            ("Do akého tímu patrí Eva_Kovacova?", "Eva_Kovacova", "BK_Univerzita"),
            ("Kde sa koná TenisovyTurnaj_2026?", "TenisovyTurnaj_2026", "MestskyTenisovyKurt"),
        ]:
            record = next(item for item in records if item["id"] == "ONTO01:" + identifier)
            result = generate_answer(question, [{"chunk": record}], Settings(),
                                     ScriptedModel([response(question)]))
            self.assertIn(expected, result["answer"])
            self.assertEqual(result["sources"], ["S1"])


class HybridEntityRegressionTests(unittest.TestCase):
    def test_named_individual_is_retained_when_dense_ranking_prefers_other_chunks(self):
        chunks = [member_hit()["chunk"]]
        for number in range(60):
            chunk = dict(pdf_hit()["chunk"])
            chunk.update(id=f"PDF01:p{number + 1:04d}:c000", pdf_page=number + 1,
                         title="Tím", text="Tím a členstvo v tíme; všeobecné vysvetlenie.")
            chunks.append(chunk)
        vectors = np.array([[0, 1]] + [[1, 0]] * 60, dtype=np.float32)
        settings = replace(Settings(), embedding_model="test-embedding")
        class EmbeddingDouble:
            def model_digest(self, model):
                return "test-digest"
            def embed(self, model, texts):
                return np.array([[1, 0]], dtype=np.float32)
        index = Retriever(chunks, {"embedding_model": "test-embedding", "embedding_digest": "test-digest"}, vectors)
        hits = index.search("V ktorom tíme je Person_A?", settings, EmbeddingDouble(), mode="hybrid")
        self.assertEqual(hits[0]["chunk"]["id"], "ONTO01:Person_A")


if __name__ == "__main__":
    unittest.main()
