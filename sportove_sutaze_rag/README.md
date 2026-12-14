# Športové súťaže - lokálny RAG

Lokálna aplikácia v slovenčine nad 10 PDF a ontológiou z prvého zadania. Obsahuje vyhľadávanie BM25, sémantické vyhľadávanie cez Ollama, spojenie výsledkov RRF, generovanie odpovede a zobrazenie pôvodných strán PDF. Model odpovedí sa mení v rozhraní.


| Súbor | Účel |
| --- | --- |
| `01_instalacia.bat` | Vytvorí Python prostredie a nainštaluje knižnice. |
| `02_modely.bat` | Stiahne dva modely z aktuálneho nastavenia do Ollama. |
| `03_spustit.bat` | Spustí web na http://127.0.0.1:8501. |
| `DOKUMENTACIA_SK.md` | Architektúra, metódy, ontológia a rozsah overenia. |
| `OBHAJOBA_SK_UA.md` | Vysvetlenie projektu a návrh textu na obhajobu. |
| `reports/` | Výsledky merania vyhľadávania a správa o overení. |
| `metadata/documents_inventory.csv` | Pôvod, verzie a odkazy na 10 zdrojových PDF. |

Predvolené modely: `qwen3:4b` na odpovede a `embeddinggemma` na embeddings. Internet je potrebný na prvotnú inštaláciu a stiahnutie modelov; inferencia sa používa cez miestnu Ollama. Vyhľadávanie úryvkov BM25 funguje aj bez nej. Predpripravený index obsahuje iba textové podklady; sémantické vektory sa vytvoria na tvojom počítači.

Overené prostredie: Python 3.12, Streamlit 1.67.0, PyMuPDF 1.26.6, NumPy 2.5.5. Skutočná inferencia Ollama nebola v prípravnom prostredí spustená. Rozhranie API bolo overené simulovaným HTTP serverom; tento test nie je meraním kvality LLM.

