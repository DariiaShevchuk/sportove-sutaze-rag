"""Download the 10 source PDFs listed in metadata/documents.json.

Run with Python 3: python scripts/download_pdfs.py
Uses the standard library. Existing valid PDF files are retained.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import sys
import urllib.error
import urllib.request


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "metadata" / "documents.json"
DESTINATION = ROOT / "data" / "pdf"


def valid_pdf(path):
    if not path.is_file() or path.stat().st_size < 500:
        return False
    with path.open("rb") as stream:
        return b"%PDF-" in stream.read(1024)


def download(document):
    target = DESTINATION / document["filename"]
    if valid_pdf(target):
        return {"doc_id": document["doc_id"], "status": "exists", "filename": target.name,
                "bytes": target.stat().st_size, "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}
    temporary = target.with_suffix(".pdf.part")
    request = urllib.request.Request(document["download_url"], headers={
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/pdf,*/*;q=0.8",
        "Referer": document["source_url"],
    })
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            data = response.read(50 * 1024 * 1024 + 1)
        if len(data) > 50 * 1024 * 1024:
            raise ValueError("PDF is larger than 50 MiB")
        temporary.write_bytes(data)
        if not valid_pdf(temporary):
            raise ValueError("The response is not a PDF")
        temporary.replace(target)
        return {"doc_id": document["doc_id"], "status": "downloaded", "filename": target.name,
                "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    except Exception as error:
        temporary.unlink(missing_ok=True)
        return {"doc_id": document["doc_id"], "status": "failed", "filename": target.name,
                "error": str(error), "manual_download_url": document["download_url"]}


def main():
    documents = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if len(documents) != 10 or len({d["filename"] for d in documents}) != 10:
        raise ValueError("Expected exactly 10 distinct source documents")
    DESTINATION.mkdir(parents=True, exist_ok=True)
    results = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        tasks = [pool.submit(download, document) for document in documents]
        for task in as_completed(tasks):
            result = task.result()
            results.append(result)
            print(json.dumps(result, ensure_ascii=False), flush=True)
    results.sort(key=lambda item: item["doc_id"])
    (ROOT / "metadata" / "download_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    failed = [item for item in results if item["status"] == "failed"]
    print(f"Downloaded or already present: {len(results) - len(failed)}/10", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
