# Športové súťaže - lokálny RAG

Lokálna aplikácia v slovenčine nad 10 PDF a ontológiou z prvého zadania. Obsahuje vyhľadávanie BM25, sémantické vyhľadávanie cez Ollama, spojenie výsledkov RRF, generovanie odpovede a zobrazenie pôvodných strán PDF. Model odpovedí sa mení v rozhraní.

**Почни з [SPUSTENIE_UA.md](SPUSTENIE_UA.md).** Там є порядок запуску на Windows та пояснення українською.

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

Aktualizácia 11. 12. 2026: kontrola odmieta odpoveď, ktorá iba opakuje otázku. Pri jednoduchých otázkach o členstve v tíme, mieste konania, veku alebo trénerovi vie použiť priamo explicitné tvrdenie z dohľadanej ontológie, ak výstup LLM zlyhá alebo neobsahuje očakávanú hodnotu. Taká odpoveď je v rozhraní osobitne označená. Pri presnom mene jedinca sa jeho záznam zachová vo výsledkoch aj po RRF. Existujúci sémantický index zostáva kompatibilný. Postup aktualizácie je v `OPRAVA_UA.md`; rozsah testov v `reports/OPRAVA_2026_12_11_SK.md`.

Verzia **2026-12-11.2** mení aj generovanie nad PDF: čitateľné dôkazy pred otázkou, prvá odpoveď ako text s citáciami, pri chybe čerstvý pokus s JSON schémou. Pre Qwen3 sa používajú odporúčané parametre non-thinking režimu. Pri ďalšom zlyhaní možno rozbaliť alebo stiahnuť presné výstupy modelu v časti Podrobnosti chyby modelu. Počet úspešných programových testov je 30; lokálnu kvalitu skutočnej LLM treba opäť preveriť. Protokol: `reports/OPRAVA_GENEROVANIA_SK.md`.

Verzia **2026-12-14.1** oddeľuje konečnú odpoveď od inline blokov `<think>`, vrátane výstupu s osamelým `</think>`. Čistenie predchádza kontrole citácií a používajú ho aj história a diagnostika. Lokálne používateľské výstupy už potvrdili správny tím Adam_Novak, termín tenisovej sezóny a odmietnutie otázky na chýbajúce góly; prvé dva výstupy ešte obsahovali služobný text. Overenie a hranice tejto opravy sú v `reports/VYSTUP_2026_12_14_SK.md`.

Verzia **2026-12-14.2** dopĺňa kontroly cien a číselných pravidiel s dohľadaným odkazom na výnimku. Cenu bez príslušnej sumy, meny a pri otázke na dnešok aj dátumu neodovzdáva modelu na odhad. Pri chýbajúcich číselných podmienkach pravidla môže zobraziť označený doslovný výber ustanovení. Odmieta tiež nedokončené alebo príliš dlhé výstupy. Rozsah kontrol je obmedzený a nenahrádza všeobecné overovanie pravdivosti; protokol je v `reports/PODKLADY_2026_12_14_SK.md`.
