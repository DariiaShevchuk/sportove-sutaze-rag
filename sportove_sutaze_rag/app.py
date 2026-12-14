from dataclasses import replace
import json
import os
from pathlib import Path
import pymupdf as fitz
import streamlit as st
from sport_rag.config import Settings
from sport_rag.knowledge import build_index, fingerprint, manifest, read_index
from sport_rag.ollama_client import OllamaClient, OllamaError, canonical_model
from sport_rag.answer import generate_answer
from sport_rag.output import clean_model_response, final_answer_text


ROOT = Path(os.environ.get("SPORT_RAG_ROOT", Path(__file__).resolve().parent)).resolve()
st.set_page_config(page_title="Športové súťaže | RAG", page_icon="🏆", layout="wide")


@st.cache_resource(show_spinner=False)
def load_search(root, stamp):
    return read_index(Path(root))


@st.cache_data(ttl=10, show_spinner=False)
def connection_status(address):
    try:
        return {"models": OllamaClient(address).models(), "error": None}
    except OllamaError as error:
        return {"models": [], "error": str(error)}


@st.cache_data(show_spinner=False)
def page_image(path, page_number, modified):
    with fitz.open(path) as document:
        page = document[page_number - 1]
        return page.get_pixmap(matrix=fitz.Matrix(1.2, 1.2), alpha=False).tobytes("png")


def render_sources(hits, prefix, cited=None):
    cited = set(cited or [])
    with st.expander("Zdroje a nájdené úryvky", expanded=False):
        if not hits:
            st.write("Nenašli sa vhodné úryvky.")
        for number, hit in enumerate(hits, 1):
            chunk = hit["chunk"]
            label = f"S{number}"
            used = " · citovaný zdroj" if label in cited else ""
            st.markdown(f"**[{label}] {chunk['title']}{used}**")
            location = f"PDF strana {chunk['pdf_page']}" if chunk["source_type"] == "pdf" else chunk["id"]
            st.caption(location + " · " + chunk["version"])
            st.write(chunk["text"])
            if chunk["source_type"] == "pdf":
                left, right = st.columns([1, 3])
                if left.button("Zobraziť stranu", key=f"{prefix}_show_{number}"):
                    st.session_state[prefix + "_preview"] = chunk["id"]
                right.link_button("Zdrojový web", chunk["source_url"])
                if st.session_state.get(prefix + "_preview") == chunk["id"]:
                    path = ROOT / "data/pdf" / chunk["source_file"]
                    st.image(page_image(str(path), chunk["pdf_page"], path.stat().st_mtime_ns),
                             caption=location, width="stretch")
                    st.download_button("Stiahnuť celé PDF", path.read_bytes(), file_name=path.name,
                                       mime="application/pdf", key=f"{prefix}_download_{number}")
            if number != len(hits):
                st.divider()


def render_result(entry, prefix):
    if entry.get("answer"):
        answer = final_answer_text(entry["answer"])
        if answer:
            st.markdown(answer)
        else:
            st.info("Model neposkytol konečnú odpoveď. Polož otázku znova.")
    if entry.get("error"):
        st.info(entry["error"])
    if entry.get("diagnostics"):
        details = dict(entry["diagnostics"])
        details["outputs"] = [dict(item, response=clean_model_response(item["response"]))
                              for item in details.get("outputs", [])]
        with st.expander("Podrobnosti chyby modelu"):
            st.json(details)
            st.download_button("Stiahnuť podrobnosti chyby", json.dumps(details, ensure_ascii=False, indent=2),
                               file_name="chyba_odpovede.json", mime="application/json", key=prefix + "_diagnostics")
    if entry["kind"] == "snippets":
        st.write("Vyhľadané úryvky nájdeš v zdrojoch nižšie.")
    if entry.get("answer_method") == "ontology_facts":
        st.caption("Odpoveď overená z explicitného tvrdenia školskej ontológie.")
    if entry.get("answer_method") == "source_extract":
        st.caption("Doslovný výber z nájdených zdrojov vrátane súvisiacich ustanovení.")
    if entry.get("answer_method") == "evidence_guard":
        st.caption("Overenie podkladov: požadovaný údaj nie je doložený v nájdených zdrojoch.")
    if entry.get("generation_model"):
        st.caption("Vybraný model odpovedí: " + entry["generation_model"])
    st.caption("Vyhľadávanie: " + ("BM25 + embeddings" if entry["mode"] == "hybrid" else "BM25 podľa slov"))
    render_sources(entry["hits"], prefix, entry.get("sources"))


try:
    settings = Settings.load(ROOT)
    documents = manifest(ROOT)
except (ValueError, OSError) as error:
    st.error("Nepodarilo sa načítať nastavenia alebo dokumenty: " + str(error))
    st.stop()

status = connection_status(settings.ollama_url)
with st.sidebar:
    st.markdown("### Nastavenia asistenta")
    if status["error"]:
        st.caption("○ Ollama zatiaľ nie je pripojená")
    else:
        st.caption("● Ollama je pripojená")
    installed = [item.get("name", "") for item in status["models"]
                 if not any(word in item.get("name", "").lower() for word in ["embed", "nomic", "bge"])]
    choices = list(dict.fromkeys([settings.generation_model] + installed + ["Iný model…"]))
    with st.form("settings_form"):
        chosen = st.selectbox("Model odpovedí", choices, key="model_choice")
        custom = st.text_input("Vlastný názov modelu", placeholder="napr. qwen3:1.7b", key="custom_model")
        embedding = st.text_input("Model pre vyhľadávanie", settings.embedding_model, key="embedding_model")
        address = st.text_input("Adresa Ollama", settings.ollama_url, key="ollama_address")
        top_k = st.slider("Počet úryvkov pre odpoveď", 1, 12, settings.top_k, key="top_k")
        if st.form_submit_button("Uložiť nastavenia", width="stretch"):
            try:
                selected = custom.strip() if chosen == "Iný model…" else chosen
                replace(settings, generation_model=selected, embedding_model=embedding.strip(),
                        ollama_url=address.strip().rstrip("/"), top_k=top_k).save(ROOT)
                connection_status.clear()
                st.rerun()
            except (ValueError, OSError) as error:
                st.error(str(error))
    if st.button("Obnoviť pripojenie", width="stretch"):
        connection_status.clear()
        st.rerun()
    st.caption("Model môžeš zmeniť bez úpravy kódu. Vlastný názov sa použije po voľbe Iný model…")
    st.caption("Verzia aplikácie: 2026-12-14.2")
    with st.expander("Prvé spustenie a modely"):
        st.write("Nainštaluj a spusti Ollama. V termináli potom stiahni oba modely:")
        st.code(f"ollama pull {settings.generation_model}\nollama pull {settings.embedding_model}")
        st.write("Pri slabšom počítači môžeš zvoliť napríklad qwen3:1.7b. Kvalitu treba overiť na otázkach.")

st.markdown("<div style='letter-spacing:.12em;font-size:.8rem;color:#49736a'>LOKÁLNY ŠTUDIJNÝ ASISTENT</div>", unsafe_allow_html=True)
st.title("Športové súťaže")
st.write("Odpovede z pravidiel, súťažných poriadkov a tvojej ontológie. Každý použitý zdroj si môžeš otvoriť.")

try:
    current_fingerprint = fingerprint(ROOT, settings)
    metadata_path = ROOT / "data/index/index_meta.json"
    existing = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    if existing.get("fingerprint") != current_fingerprint:
        with st.spinner("Pripravujem texty PDF a ontológiu pre prvé vyhľadávanie…"):
            build_index(ROOT, settings)
        load_search.clear()
    index = load_search(str(ROOT), metadata_path.stat().st_mtime_ns)
except (ValueError, OSError, RuntimeError) as error:
    st.error("Príprava zdrojov sa nepodarila: " + str(error))
    st.stop()

metrics = st.columns(4)
metrics[0].metric("Dokumenty PDF", index.metadata["pdf_count"])
metrics[1].metric("Strany PDF", index.metadata["pdf_pages"])
metrics[2].metric("Záznamy ontológie", index.metadata["ontology_records"])
metrics[3].metric("Úryvky spolu", index.metadata["chunk_count"])

with st.sidebar:
    st.divider()
    st.markdown("**Sémantické vyhľadávanie**")
    compatible = (index.vectors is not None and
                  canonical_model(settings.embedding_model) == canonical_model(index.metadata["embedding_model"]))
    st.caption("Pripravené" if compatible else "Treba pripraviť embeddings")
    if st.button("Pripraviť sémantický index", disabled=bool(status["error"]), width="stretch"):
        progress = st.progress(0, text="Pripravujem index…")
        try:
            build_index(ROOT, settings, OllamaClient(settings.ollama_url, settings.timeout_seconds), semantic=True,
                        progress=lambda value, text: progress.progress(value, text=text))
            load_search.clear()
            st.rerun()
        except (ValueError, OSError, OllamaError) as error:
            st.error(str(error))
    st.caption("Po zmene embeddingového modelu je potrebný nový sémantický index.")

questions_tab, sources_tab, explanation_tab = st.tabs(["Otázky", "Zdroje", "Ako to funguje"])
with questions_tab:
    left, right = st.columns([2, 1])
    response_mode = left.radio("Výstup", ["RAG odpoveď", "Iba úryvky"], horizontal=True, key="response_mode")
    sport = right.selectbox("Šport", ["Všetky športy"] + sorted({row["sport"] for row in documents}), key="sport_filter")
    retrieval_mode = "hybrid" if compatible and not status["error"] else "lexical"
    if retrieval_mode == "lexical":
        st.info("Teraz hľadáš podľa slov. Pre hľadanie podľa významu pripoj Ollama a priprav sémantický index vľavo.")
    examples = st.columns(3)
    for column, label, question in [
        (examples[0], "Pravidlá futbalu", "Aký je štandardný hrací čas futbalového stretnutia?"),
        (examples[1], "Tímy v ontológii", "V ktorom tíme je Adam_Novak podľa našej ontológie?"),
        (examples[2], "Tenisová sezóna", "Kedy sa začína a končí tenisová sezóna podľa STZ?"),
    ]:
        if column.button(label, width="stretch"):
            st.session_state["pending_question"] = question
    if "messages" not in st.session_state:
        st.session_state["messages"] = []
    if st.session_state["messages"] and st.button("Vymazať rozhovor", key="clear_chat"):
        st.session_state["messages"] = []
        st.rerun()
    for number, entry in enumerate(st.session_state["messages"]):
        with st.chat_message("user"):
            st.write(entry["question"])
        with st.chat_message("assistant"):
            render_result(entry, "history_" + str(number))
    entered = st.chat_input("Opýtaj sa na pravidlá, súťaže alebo údaje z ontológie…", max_chars=2000)
    question = entered or st.session_state.pop("pending_question", None)
    if question:
        with st.chat_message("user"):
            st.write(question)
        with st.chat_message("assistant"):
            entry = {"question": question, "answer": None, "hits": [], "sources": [],
                     "kind": "snippets", "mode": retrieval_mode, "error": None,
                     "generation_model": settings.generation_model}
            try:
                client = OllamaClient(settings.ollama_url, settings.timeout_seconds)
                with st.spinner("Vyhľadávam v zdrojoch…"):
                    entry["hits"] = index.search(question, settings, client, retrieval_mode, sport)
                if response_mode == "RAG odpoveď":
                    with st.spinner("Miestny model pripravuje odpoveď…"):
                        result = generate_answer(question, entry["hits"], settings, client)
                    entry.update(answer=result["answer"], sources=result["sources"], kind="answer",
                                 generation_model=settings.generation_model,
                                 answer_method=result.get("answer_method", "llm"))
            except (ValueError, OSError, OllamaError) as error:
                entry["error"] = str(error)
                if getattr(error, "diagnostics", None):
                    entry["diagnostics"] = error.diagnostics
            st.session_state["messages"].append(entry)
            render_result(entry, "history_" + str(len(st.session_state["messages"]) - 1))

with sources_tab:
    st.subheader("Podklady asistenta")
    st.write("Pravidlá a poriadky sú uložené lokálne. Odpoveď vždy treba posudzovať podľa konkrétnej verzie zdroja.")
    for row in documents:
        with st.expander(row["doc_id"] + " · " + row["title"]):
            st.write(row["purpose_sk"])
            st.caption(row["language"].upper() + " · " + row["version"])
            st.link_button("Stránka vydavateľa", row["source_url"])
            path = ROOT / "data/pdf" / row["filename"]
            st.download_button("Stiahnuť PDF", path.read_bytes(), file_name=path.name,
                               mime="application/pdf", key="source_" + row["doc_id"])
    st.markdown("#### Ontológia z prvého zadania")
    st.write("Model obsahuje triedy, vzťahy a fiktívne ukážkové osoby či tímy. Vekové triedy modelu nenahrádzajú oficiálne kategórie zväzov.")
    st.download_button("Stiahnuť ontológiu OWL", (ROOT / "data/ontology/Sportove_sutaze_WEB_simple.owl").read_bytes(),
                       file_name="Sportove_sutaze_WEB_simple.owl", key="download_owl")
    st.dataframe([{"Typ": key, "Počet": value} for key, value in index.metadata["ontology_counts"].items()],
                 hide_index=True, width="stretch")

with explanation_tab:
    st.subheader("Ako vzniká odpoveď")
    st.markdown("""1. Aplikácia načíta PDF a explicitné údaje z OWL ontológie.
2. Text rozdelí na úryvky; zachová dokument a fyzickú stranu PDF.
3. BM25 hľadá podľa slov. Sémantický index porovnáva význam pomocou embeddings.
4. Pri hybridnom hľadaní spojí obe poradia metódou Reciprocal Rank Fusion.
5. Miestny jazykový model dostane otázku a nájdené dôkazy, z ktorých vytvorí odpoveď.
6. Aplikácia skontroluje formát, citácie a opakovanie otázky. Pri chybe môže jednoduchý vzťah z ontológie zodpovedať priamo z explicitného tvrdenia; taký výsledok je označený.
7. Pod odpoveďou si môžeš overiť citované úryvky a pôvodnú stranu PDF.""")
    st.write("Ontológia sa zapája prostredníctvom textových záznamov s identifikátormi. Aplikácia nevykonáva OWL logické odvodzovanie ani SPARQL dotazy.")
    st.caption("Čísla strán v aplikácii sú fyzické strany PDF od 1; tlačené číslovanie dokumentu môže byť odlišné.")
