import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from sport_rag.config import Settings
from sport_rag.ollama_client import OllamaClient
from sport_rag.answer import NO_EVIDENCE
from test_core import fixture, PROJECT


class WebAppTests(unittest.TestCase):
    def test_ticket_question_cannot_display_unsupported_price(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture(root)
            Settings(ollama_url="http://127.0.0.1:11993").save(root)
            with patch.dict(os.environ, {"SPORT_RAG_ROOT": str(root)}), \
                 patch.object(OllamaClient, "models", return_value=[{"name": "qwen3:4b"}]), \
                 patch.object(OllamaClient, "chat", return_value="Cena je 16 EUR [S1].") as chat:
                app = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=30).run()
                app.session_state["pending_question"] = "Aká je dnes cena vstupenky na zápas BK_Univerzita?"
                app.run()
                self.assertFalse(app.exception)
                entry = app.session_state["messages"][-1]
                self.assertEqual(entry["answer"], NO_EVIDENCE)
                self.assertEqual(entry["answer_method"], "evidence_guard")
                self.assertEqual(chat.call_count, 0)
                self.assertTrue(any("požadovaný údaj nie je doložený" in item.value for item in app.caption))

    def test_old_history_answer_does_not_render_inline_thinking(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture(root)
            Settings(ollama_url="http://127.0.0.1:11992").save(root)
            with patch.dict(os.environ, {"SPORT_RAG_ROOT": str(root)}), \
                 patch.object(OllamaClient, "models", return_value=[]):
                app = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=30).run()
                answer = "Adam_Novak je členom tímu FK_Mesto [S1]."
                app.session_state["messages"] = [{"question": "V ktorom tíme je Adam_Novak?",
                    "answer": "INTERNAL_PREFIX </think>\n" + answer, "hits": [], "sources": ["S1"],
                    "kind": "answer", "mode": "lexical", "error": None}]
                app.run()
                self.assertFalse(app.exception)
                rendered = [item.value for item in app.markdown]
                self.assertIn(answer, rendered)
                self.assertFalse(any("INTERNAL_PREFIX" in value for value in rendered))

    def test_repeated_model_echo_keeps_sources_and_downloadable_diagnostics(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture(root)
            Settings(ollama_url="http://127.0.0.1:11991").save(root)
            question = "Kedy sa začína a končí tenisová sezóna podľa STZ?"
            with patch.dict(os.environ, {"SPORT_RAG_ROOT": str(root)}), \
                 patch.object(OllamaClient, "models", return_value=[{"name": "qwen3:4b"}]), \
                 patch.object(OllamaClient, "chat", return_value=question):
                app = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=30).run()
                next(button for button in app.button if button.label == "Tenisová sezóna").click().run()
                self.assertFalse(app.exception)
                result = app.session_state["messages"][-1]
                self.assertIn("zopakoval otázku", result["error"])
                self.assertTrue(result["hits"])
                self.assertEqual(len(result["diagnostics"]["outputs"]), 2)
                self.assertEqual(result["generation_model"], "qwen3:4b")
                self.assertTrue(any(item.label == "Podrobnosti chyby modelu" for item in app.expander))
                self.assertTrue(any("2026-12-14.2" in item.value for item in app.caption))

    def test_search_and_model_settings_without_ollama(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture(root)
            with patch.dict(os.environ, {"SPORT_RAG_ROOT": str(root)}):
                app = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=30).run()
                self.assertFalse(app.exception)
                app.radio(key="response_mode").set_value("Iba úryvky").run()
                next(button for button in app.button if button.label == "Tímy v ontológii").click().run()
                self.assertFalse(app.exception)
                result = app.session_state["messages"][-1]
                self.assertEqual(result["hits"][0]["chunk"]["id"], "ONTO01:Adam_Novak")
                self.assertEqual(result["kind"], "snippets")
                # Polia formulára odošleme spolu; samotná zmena v ňom nerobí rerun.
                app.selectbox(key="model_choice").set_value("Iný model…")
                app.text_input(key="custom_model").set_value("qwen3:1.7b")
                next(button for button in app.button if button.label == "Uložiť nastavenia").click().run()
                self.assertFalse(app.exception)
                self.assertEqual(Settings.load(root).generation_model, "qwen3:1.7b")


if __name__ == "__main__":
    unittest.main()
