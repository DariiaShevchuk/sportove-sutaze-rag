import argparse
import json
from pathlib import Path
from sport_rag.config import Settings
from sport_rag.knowledge import read_index, build_index, fingerprint
from sport_rag.ollama_client import OllamaClient
from sport_rag.answer import generate_answer


def main():
    parser = argparse.ArgumentParser(description="Vyhľadávanie a odpoveď bez webového rozhrania.")
    parser.add_argument("question")
    parser.add_argument("--lexical", action="store_true")
    parser.add_argument("--answer", action="store_true", help="Vytvoriť aj odpoveď cez lokálny model")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    settings = Settings.load(root)
    if not (root / "data/index/index_meta.json").exists():
        build_index(root, settings)
    index = read_index(root)
    if index.metadata["fingerprint"] != fingerprint(root, settings):
        raise ValueError("Zdroje sa zmenili. Najprv vytvorte index znova.")
    client = OllamaClient(settings.ollama_url, settings.timeout_seconds)
    mode = "lexical" if args.lexical or index.vectors is None else "hybrid"
    hits = index.search(args.question, settings, client, mode)
    result = {"question": args.question, "retrieval_mode": mode, "hits": hits}
    if args.answer:
        result["response"] = generate_answer(args.question, hits, settings, client)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
