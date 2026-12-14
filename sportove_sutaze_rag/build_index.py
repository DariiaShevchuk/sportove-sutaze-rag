import argparse
from dataclasses import replace
import json
from pathlib import Path
from sport_rag.config import Settings
from sport_rag.knowledge import build_index
from sport_rag.ollama_client import OllamaClient


def main():
    parser = argparse.ArgumentParser(description="Vytvorenie lokálneho indexu PDF a ontológie.")
    parser.add_argument("--lexical-only", action="store_true", help="BM25 bez Ollama a bez embeddings")
    parser.add_argument("--embedding-model", help="Názov nainštalovaného embeddingového modelu Ollama")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    settings = Settings.load(root)
    if args.embedding_model:
        settings = replace(settings, embedding_model=args.embedding_model).validate()
    client = OllamaClient(settings.ollama_url, settings.timeout_seconds)
    metadata = build_index(root, settings, client, semantic=not args.lexical_only,
                           progress=lambda value, text: print(f"{value:.0%} {text}", flush=True))
    print(json.dumps(metadata, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
