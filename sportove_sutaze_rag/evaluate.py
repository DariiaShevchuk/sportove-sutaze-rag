"""Meria nájdenie očakávaného zdroja; nemeria automaticky pravdivosť odpovedí."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from sport_rag.config import Settings
from sport_rag.knowledge import read_index, fingerprint
from sport_rag.ollama_client import OllamaClient
from sport_rag.answer import generate_answer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lexical", action="store_true")
    parser.add_argument("--generate", action="store_true", help="Použiť aj skutočný lokálny model na odpovede")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    settings = Settings.load(root)
    index = read_index(root)
    if index.metadata["fingerprint"] != fingerprint(root, settings):
        raise ValueError("Index nezodpovedá aktuálnym zdrojom.")
    client = OllamaClient(settings.ollama_url, settings.timeout_seconds)
    mode = "lexical" if args.lexical or index.vectors is None else "hybrid"
    questions = json.loads((root / "metadata/test_questions.json").read_text(encoding="utf-8"))
    results = []
    for question in questions:
        hits = index.search(question["question_sk"], settings, client, mode, top_k=5)
        expected = set(question["expected_sources"])
        found = {key for hit in hits for key in [hit["chunk"]["doc_id"], hit["chunk"]["id"]]}
        row = {"id": question["id"], "question": question["question_sk"],
               "expected_sources": sorted(expected), "retrieved_ids": [hit["chunk"]["id"] for hit in hits],
               "any_expected_source_at_5": bool(expected & found) if expected else None}
        if args.generate:
            row["response"] = generate_answer(question["question_sk"], hits, settings, client)
            row["manual_correctness_review"] = "not_performed"
        results.append(row)
        print(question["id"] + ": " + str(row["any_expected_source_at_5"]), flush=True)
    supported = [row for row in results if row["expected_sources"]]
    hit_count = sum(row["any_expected_source_at_5"] for row in supported)
    report = {"created_at": datetime.now(timezone.utc).isoformat(), "mode": mode,
              "embedding_model": index.metadata.get("embedding_model") if mode == "hybrid" else None,
              "generation_model": settings.generation_model if args.generate else None,
              "supported_questions": len(supported), "questions_with_expected_source_at_5": hit_count,
              "source_hit_rate_at_5": hit_count / len(supported) if supported else None,
              "metric_definition": "At least one expected document/entity among the top 5 retrieved chunks. Not answer accuracy or precision@5.",
              "generation_evaluated": args.generate, "answer_correctness_evaluated": False, "results": results}
    destination = root / "reports" / ("evaluation_" + mode + ("_with_answers" if args.generate else "") + ".json")
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Očakávaný zdroj medzi prvými 5: {hit_count}/{len(supported)}")
    print(str(destination))


if __name__ == "__main__":
    main()
