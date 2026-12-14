"""Malý klient oficiálneho lokálneho API Ollama, bez cloudového kľúča."""

import json
import urllib.error
import urllib.request
import numpy as np
from .output import clean_model_response


class OllamaError(RuntimeError):
    pass


class ModelOutputError(OllamaError):
    """Chybný alebo nedokončený obsah, nie chyba pripojenia."""


def canonical_model(name):
    return name if ":" in name.rsplit("/", 1)[-1] else name + ":latest"


def normalize_vectors(values, expected_rows=None):
    vectors = np.asarray(values, dtype=np.float32)
    if vectors.ndim != 2 or vectors.shape[1] == 0 or not np.isfinite(vectors).all():
        raise OllamaError("Embeddingový model vrátil neplatné vektory.")
    if expected_rows is not None and vectors.shape[0] != expected_rows:
        raise OllamaError("Počet vektorov sa nezhoduje s počtom vstupov.")
    lengths = np.linalg.norm(vectors, axis=1, keepdims=True)
    if (lengths < 1e-12).any():
        raise OllamaError("Embeddingový model vrátil nulový vektor.")
    return vectors / lengths


class OllamaClient:
    def __init__(self, base_url="http://127.0.0.1:11434", timeout=240):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def request(self, endpoint, payload=None, timeout=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(self.base_url + endpoint, data=data,
                                        headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=timeout or self.timeout) as response:
                result = json.load(response)
        except urllib.error.HTTPError as error:
            try:
                detail = json.loads(error.read().decode("utf-8")).get("error", str(error))
            except (ValueError, UnicodeError):
                detail = str(error)
            raise OllamaError(f"Ollama: {detail}") from error
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise OllamaError("Ollama neodpovedá. Spustite Ollama a skontrolujte adresu v nastaveniach.") from error
        except (ValueError, UnicodeError) as error:
            raise OllamaError("Ollama vrátila nečitateľnú odpoveď API.") from error
        if not isinstance(result, dict) or result.get("error"):
            raise OllamaError(str(result.get("error", "Neplatná odpoveď API.")) if isinstance(result, dict)
                              else "Neplatná odpoveď API.")
        return result

    def models(self):
        return self.request("/api/tags", timeout=3).get("models", [])

    def model_digest(self, model):
        for item in self.models():
            if canonical_model(item.get("name", "")) == canonical_model(model):
                return item.get("digest", "")
        raise OllamaError(f"Model {model} nie je nainštalovaný. V termináli použite: ollama pull {model}")

    def embed(self, model, texts):
        result = self.request("/api/embed", {"model": model, "input": texts, "truncate": False,
                                              "keep_alive": "5m"})
        return normalize_vectors(result.get("embeddings", []), len(texts))

    def chat(self, model, messages, schema, settings):
        payload = {
            "model": model, "messages": messages, "stream": False,
            "keep_alive": "5m", "options": {"temperature": 0.1, "num_predict": settings.answer_tokens,
                                            "num_ctx": settings.context_tokens},
        }
        if schema is not None:
            payload["format"] = schema
        # Predvolený Qwen3 vie odpovedať bez dlhého interného uvažovania.
        family = model.split("/")[-1].split(":")[0].lower()
        if family == "qwen3" or family.startswith("qwen3-"):
            payload["think"] = False
            # Odporúčanie Qwen3 pre non-thinking režim; iné modely nemeníme.
            payload["options"].update(temperature=0.7, top_p=0.8, top_k=20, min_p=0)
        result = self.request("/api/chat", payload)
        if result.get("done") is False or result.get("done_reason") == "length":
            raise ModelOutputError("Model nedokončil odpoveď v limite výstupu.")
        text = result.get("message", {}).get("content", "")
        if not isinstance(text, str) or not text.strip():
            raise OllamaError("Model neposkytol text odpovede. Skúste vyšší limit alebo iný model.")
        # message.thinking sa nepoužíva; staršie výstupy môžu mať blok aj v content.
        return clean_model_response(text)


def document_input(model, chunk):
    if model.split("/")[-1].startswith("embeddinggemma"):
        return f"title: {chunk['title']} | text: {chunk['text']}"
    return chunk["title"] + "\n" + chunk["text"]


def query_input(model, question):
    if model.split("/")[-1].startswith("embeddinggemma"):
        return "task: search result | query: " + question
    return question
