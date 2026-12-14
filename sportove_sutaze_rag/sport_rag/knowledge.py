"""Príprava dokumentov, lokálne indexy a vyhľadávanie BM25 + vektory."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import unicodedata
import uuid
import pymupdf as fitz
import numpy as np
from .ollama_client import canonical_model, document_input, query_input, normalize_vectors, OllamaError
from .ontology import read_ontology


INDEX_VERSION = 1
STOPWORDS = set("a aj ako aky ake aké ale alebo aby az až bez bol bola boli by byt byť co čo ci či do je jeho jej ich k kde ked keď kto ktory ktorý ktora ktorá ktore ktoré ma má na nad nie o od po pod podla podľa pre pri sa si so som su sú ten to toto tu tie v vo za z zo the a an is are of in to on what how which according our nas nasa nase náš naša naše prosim prosím".split())
STOPWORDS = {''.join(c for c in unicodedata.normalize('NFKD', word) if not unicodedata.combining(c)) for word in STOPWORDS}


def fold(text):
    text = "".join(char for char in unicodedata.normalize("NFKD", text)
                   if not unicodedata.combining(char))
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text).lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def tokens(text):
    return [word for word in fold(text).split() if word not in STOPWORDS and (len(word) > 1 or word.isdigit())]


def expanded_query(question):
    """Malý doménový slovník pre pomocné lexikálne hľadanie SK/EN, nie preklad modelom."""
    terms = tokens(question)
    synonyms = {
        "futbal": "football soccer futbalu futbaloveho",
        "basketbal": "basketball basketbalu basketbalovom",
        "tenis": "tennis tenisu tenisova tenisovej tenisove",
        "plav": "swimming plavania plavecke plaveckych",
        "volejbal": "volleyball volejbalu volejbalove",
        "hrac": "player players hraci hracov hraca",
        "druzstv": "team teams druzstvo druzstva druzstiev",
        "tim": "team teams timu timy",
        "bod": "score scoring points bodov body bodovanie",
        "cas": "time duration casu hraci",
        "ihrisk": "court field ihrisko ihriska",
        "sezon": "season sezona sezony",
        "podan": "service serve podanie",
        "start": "starter start startera starterov",
        "volny": "freestyle volny volnom volneho sposob",
    }
    for key, values in synonyms.items():
        if any(term.startswith(key) for term in terms):
            terms.extend(tokens(values))
    return list(dict.fromkeys(terms))


def mentioned_sports(question):
    """Filter metadát pri explicitnom pomenovaní športu; porovnanie zachová oba športy."""
    words = tokens(question)
    roots = {"Futbal": ("futbal", "football", "soccer"),
             "Basketbal": ("basketbal", "basketball"), "Tenis": ("tenis", "tennis"),
             "Atletika / Beh": ("atlet", "athletic", "beze", "beh", "running"),
             "Plavanie": ("plav", "swimm", "freestyle"), "Volejbal": ("volejbal", "volleyball")}
    return {sport for sport, prefixes in roots.items() if any(word.startswith(prefixes) for word in words)}


def manifest(root):
    rows = json.loads((root / "metadata/documents.json").read_text(encoding="utf-8"))
    if not rows or len({row["doc_id"] for row in rows}) != len(rows):
        raise ValueError("Inventár neobsahuje jedinečné dokumenty.")
    for row in rows:
        if Path(row["filename"]).name != row["filename"]:
            raise ValueError("Neplatný názov dokumentu v inventári.")
    return rows


def fingerprint(root, settings):
    digest = hashlib.sha256()
    digest.update(f"{INDEX_VERSION}:{settings.chunk_size}:{settings.chunk_overlap}".encode())
    paths = [root / "metadata/documents.json", root / "data/ontology/Sportove_sutaze_WEB_simple.owl"]
    paths += [root / "data/pdf" / row["filename"] for row in manifest(root)]
    for path in paths:
        digest.update(path.name.encode())
        with path.open("rb") as stream:
            while block := stream.read(1024 * 1024):
                digest.update(block)
    return digest.hexdigest()


def split_text(text, size=1400, overlap=200):
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            candidates = [match.end() for match in re.finditer(r"[.!?]\s+|\n\n", text[start:end])]
            suitable = [point for point in candidates if point >= size * 0.65]
            if suitable:
                end = start + suitable[-1]
            else:
                space = text.rfind(" ", start + int(size * 0.7), end)
                if space > start:
                    end = space
        piece = text[start:end].strip()
        if piece:
            yield piece
        if end == len(text):
            break
        next_start = max(start + 1, end - overlap)
        # Začiatok ďalšieho úryvku zarovnáme na hranicu slova.
        while next_start < end and next_start > 0 and text[next_start - 1].isalnum() and text[next_start].isalnum():
            next_start += 1
        start = next_start


def cleaned_pages(path):
    with fitz.open(path) as document:
        if document.needs_pass:
            raise ValueError(f"PDF {path.name} vyžaduje heslo.")
        pages = [page.get_text(sort=True) for page in document]
    repeated = Counter()
    for text in pages:
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        repeated.update(set(lines[:2] + lines[-2:]))
    headers = {line for line, count in repeated.items() if count >= max(4, math.ceil(len(pages) * 0.3))}
    for number, text in enumerate(pages, 1):
        lines = text.splitlines()
        kept = [line for position, line in enumerate(lines)
                if not ((position < 3 or position >= len(lines) - 3) and
                        (line.strip() in headers or re.fullmatch(r"\s*\d{1,4}\s*", line)))]
        text = "\n".join(kept).replace("\x00", "").replace("\u00ad", "")
        text = re.sub(r"(?<=\w)-\n(?=\w)", "", text)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        yield number, text


def collect_chunks(root, settings, progress=None):
    chunks, page_count = [], 0
    documents = manifest(root)
    for index, row in enumerate(documents):
        if progress:
            progress(index / (len(documents) + 1), "Čítam " + row["title"])
        for page, text in cleaned_pages(root / "data/pdf" / row["filename"]):
            page_count += 1
            if len(text.strip()) < 25:
                continue
            for part, piece in enumerate(split_text(text, settings.chunk_size, settings.chunk_overlap)):
                chunks.append({"id": f"{row['doc_id']}:p{page:04d}:c{part:03d}",
                               "doc_id": row["doc_id"], "title": row["title"], "source_type": "pdf",
                               "source_file": row["filename"], "source_url": row["source_url"],
                               "sport": row["sport"], "language": row["language"], "pdf_page": page,
                               "version": row["version"], "text": piece})
    ontology, counts = read_ontology(root / "data/ontology/Sportove_sutaze_WEB_simple.owl")
    chunks.extend(ontology)
    if not chunks:
        raise ValueError("Zo zdrojov sa nepodarilo získať žiadny text.")
    meta = {"index_version": INDEX_VERSION, "fingerprint": fingerprint(root, settings),
            "created_at": datetime.now(timezone.utc).isoformat(), "pdf_count": len(documents),
            "pdf_pages": page_count, "chunk_count": len(chunks), "ontology_records": len(ontology),
            "ontology_counts": counts, "chunk_size": settings.chunk_size, "chunk_overlap": settings.chunk_overlap,
            "embedding_model": None, "embedding_digest": None, "mode": "lexical"}
    return chunks, meta


def save_index(root, chunks, metadata, vectors=None):
    parent = root / "data"
    parent.mkdir(parents=True, exist_ok=True)
    target = parent / "index"
    temporary = parent / ("index.new-" + uuid.uuid4().hex)
    backup = parent / ("index.old-" + uuid.uuid4().hex)
    temporary.mkdir()
    try:
        with (temporary / "chunks.jsonl").open("w", encoding="utf-8") as stream:
            for chunk in chunks:
                stream.write(json.dumps(chunk, ensure_ascii=False) + "\n")
        if vectors is not None:
            np.save(temporary / "embeddings.npy", vectors, allow_pickle=False)
        (temporary / "index_meta.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
        if target.exists():
            os.replace(target, backup)
        try:
            os.replace(temporary, target)
        except BaseException:
            if backup.exists():
                os.replace(backup, target)
            raise
        if backup.exists():
            shutil.rmtree(backup)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)


def build_index(root, settings, client=None, semantic=False, progress=None):
    chunks, metadata = collect_chunks(root, settings, progress)
    vectors = None
    if semantic:
        if client is None:
            raise ValueError("Na vytvorenie embeddings je potrebná Ollama.")
        digest = client.model_digest(settings.embedding_model)
        batches = []
        size = settings.embedding_batch_size
        for start in range(0, len(chunks), size):
            if progress:
                progress(start / len(chunks), f"Embeddings: {start}/{len(chunks)}")
            inputs = [document_input(settings.embedding_model, chunk) for chunk in chunks[start:start + size]]
            batches.append(client.embed(settings.embedding_model, inputs))
        vectors = normalize_vectors(np.vstack(batches), len(chunks))
        metadata.update(mode="hybrid", embedding_model=settings.embedding_model,
                        embedding_digest=digest, vector_dimensions=int(vectors.shape[1]))
    save_index(root, chunks, metadata, vectors)
    if progress:
        progress(1.0, "Index je pripravený.")
    return metadata


def read_index(root):
    location = root / "data/index"
    metadata = json.loads((location / "index_meta.json").read_text(encoding="utf-8"))
    if metadata.get("index_version") != INDEX_VERSION:
        raise ValueError("Verzia indexu sa zmenila; vytvorte index znova.")
    chunks = [json.loads(line) for line in (location / "chunks.jsonl").read_text(encoding="utf-8").splitlines() if line]
    if len(chunks) != metadata["chunk_count"] or len({chunk["id"] for chunk in chunks}) != len(chunks):
        raise ValueError("Index je neúplný; vytvorte ho znova.")
    vectors = None
    if metadata["mode"] == "hybrid":
        vectors = normalize_vectors(np.load(location / "embeddings.npy", allow_pickle=False), len(chunks))
    return Retriever(chunks, metadata, vectors)


class Retriever:
    def __init__(self, chunks, metadata, vectors=None):
        self.chunks, self.metadata, self.vectors = chunks, metadata, vectors
        self.counters = [Counter(tokens(chunk["title"] + "\n" + chunk["sport"] + "\n" + chunk["text"])) for chunk in chunks]
        self.headings = []
        for chunk in chunks:
            lines = [line.strip() for line in chunk["text"].splitlines() if line.strip()][:4]
            headings = [line for line in lines if len(line) <= 120 and
                        (line.isupper() or re.match(r"(?:Pravidlo|Článok|Article|RULE|KAPITOLA)\b", line, re.I))]
            self.headings.append(set(tokens(" ".join(headings))))
        self.lengths = [sum(counter.values()) for counter in self.counters]
        self.average_length = sum(self.lengths) / max(1, len(chunks))
        self.postings = defaultdict(list)
        for index, counter in enumerate(self.counters):
            for term, frequency in counter.items():
                self.postings[term].append((index, frequency))

    def lexical_scores(self, question):
        scores = defaultdict(float)
        count = len(self.chunks)
        original = set(tokens(question))
        for term in expanded_query(question):
            postings = self.postings.get(term, [])
            idf = math.log(1 + (count - len(postings) + 0.5) / (len(postings) + 0.5))
            weight = 1.0 if term in original else 0.35
            for index, frequency in postings:
                denominator = frequency + 1.5 * (0.25 + 0.75 * self.lengths[index] / max(self.average_length, 1))
                scores[index] += weight * idf * frequency * 2.5 / denominator
                if term in self.headings[index]:
                    scores[index] += 3.0 * weight * idf
        normalized = " " + fold(question) + " "
        for index, chunk in enumerate(self.chunks):
            entity = fold(chunk.get("record_id", "").partition(":")[2])
            if entity and len(entity.split()) >= 2 and " " + entity + " " in normalized:
                scores[index] += 50
        return scores

    def search(self, question, settings, client=None, mode="lexical", sport="Všetky športy", top_k=None):
        question = question.strip()
        if not question or len(question) > 2000:
            raise ValueError("Otázka musí mať 1 až 2000 znakov.")
        if mode not in {"lexical", "hybrid"}:
            raise ValueError("Neznámy režim vyhľadávania.")
        selected_sports = mentioned_sports(question) if sport == "Všetky športy" else {sport}
        allowed = {i for i, chunk in enumerate(self.chunks)
                   if not selected_sports or chunk["sport"] in selected_sports or chunk["source_type"] == "ontology"}
        lexical = self.lexical_scores(question)
        lexical_rank = sorted((i for i in allowed if lexical.get(i, 0) > 0),
                              key=lambda i: (-lexical[i], self.chunks[i]["id"]))[:60]
        cosine = {}
        if mode == "hybrid":
            if self.vectors is None or client is None:
                raise OllamaError("Sémantický index nie je pripravený. Spustite sémantické indexovanie.")
            if canonical_model(settings.embedding_model) != canonical_model(self.metadata["embedding_model"]):
                raise OllamaError("Embeddingový model sa zmenil. Vytvorte sémantický index znova.")
            if client.model_digest(settings.embedding_model) != self.metadata.get("embedding_digest"):
                raise OllamaError("Verzia embeddingového modelu sa zmenila. Vytvorte index znova.")
            query = client.embed(settings.embedding_model, [query_input(settings.embedding_model, question)])[0]
            if query.shape[0] != self.vectors.shape[1]:
                raise OllamaError("Rozmer embeddingov sa zmenil. Vytvorte index znova.")
            raw_scores = self.vectors @ query
            cosine = {i: float(raw_scores[i]) for i in allowed}
            dense_rank = sorted((i for i in allowed if cosine[i] >= 0.15),
                                key=lambda i: (-cosine[i], self.chunks[i]["id"]))[:60]
            fusion = defaultdict(float)
            for ranking in [lexical_rank, dense_rank]:
                for rank, index in enumerate(ranking, 1):
                    fusion[index] += 1 / (60 + rank)
            ranked = sorted(fusion, key=lambda i: (-fusion[i], self.chunks[i]["id"]))
            values = fusion
        else:
            ranked, values = lexical_rank, lexical
        # RRF nesmie vytlačiť z kontextu explicitne pomenovaného jedinca OWL.
        # Zvýhodnenie iba v BM25 by sa pri spojení poradí mohlo stratiť.
        normalized_question = " " + fold(question) + " "
        exact_entities = []
        for index in sorted(allowed):
            chunk = self.chunks[index]
            entity = fold(chunk.get("record_id", "").partition(":")[2])
            if (chunk.get("source_type") == "ontology" and chunk.get("entity_type") == "NamedIndividual"
                    and entity and len(entity.split()) >= 2 and " " + entity + " " in normalized_question):
                exact_entities.append(index)
        ranked = exact_entities + [index for index in ranked if index not in exact_entities]
        hits, per_page = [], Counter()
        for index in ranked:
            chunk = self.chunks[index]
            page_key = (chunk["doc_id"], chunk.get("pdf_page") or chunk["id"])
            if per_page[page_key] >= 2:
                continue
            per_page[page_key] += 1
            hits.append({"chunk": chunk, "score": float(values.get(index, 0)),
                         "bm25": float(lexical.get(index, 0)), "cosine": cosine.get(index)})
            if len(hits) >= (top_k or settings.top_k):
                break
        return hits
