# Dokumentácia - Športové súťaže RAG

## Cieľ

Vytvoriť lokálnu aplikáciu, ktorá odpovedá po slovensky na otázky o športových súťažiach na základe približne 10 PDF a ontológie z prvého zadania. Odpoveď má byť doložená konkrétnym zdrojom. Aplikácia obsahuje pripravenú integráciu lokálnych modelov Ollama; skutočné modely sa inštalujú na počítači používateľky.

## Zdroje a príprava

Korpus tvorí 10 úplných PDF: osem slovenských a dva anglické dokumenty. Pokrývajú futbal, basketbal, tenis, atletiku a beh, plávanie a volejbal. Spolu majú 867 fyzických strán. Názvy vydavateľov, verzie, URL a kontrolné súčty sú v `metadata/documents_inventory.csv`.

Text sa extrahuje pomocou PyMuPDF po jednotlivých stranách. Opakujúce sa krajné riadky a samostatné čísla strán na okrajoch sa odstraňujú. Text sa delí na úryvky s maximálne 1400 znakmi a prekrytím približne 200 znakov. Delenie uprednostňuje koniec vety a hranice slov. Strany sa nespájajú, aby sa zachovala presná citácia fyzickej strany PDF.

Aktuálna príprava vytvorila **1938 záznamov**, z toho 74 pochádza z ontológie. Každý PDF úryvok má identifikátor, dokument, názov, šport, jazyk, verziu a fyzickú stranu PDF. Číslo strany v aplikácii nemusí byť rovnaké ako tlačené číslovanie publikácie.

## Zapojenie ontológie

Pôvodný súbor `Sportove_sutaze_WEB_simple.owl` obsahuje 36 pomenovaných tried, 10 objektových a 2 dátové vlastnosti a 26 pomenovaných jedincov. Parser RDF/XML exportuje explicitné deklarácie, komentáre, priame pomenované nadtriedy, opisy vlastností a tvrdenia o jedincoch do slovenských textových záznamov. Tieto záznamy sa indexujú spolu s PDF.

Identifikátor napríklad `ONTO01:Adam_Novak` umožňuje dohľadať konkrétny prvok OWL. Fiktívne osoby a tímy zostávajú označené ako školské príklady. Vekové triedy modelu nenahrádzajú oficiálne kategórie športových zväzov. Pri otázkach o pravidlách sa má použiť príslušný predpis PDF, pri otázkach o modelových jedincoch ontológia.

Toto je textové zapojenie ontológie do RAG. Program nevykonáva OWL logické odvodzovanie ani SPARQL dotazy. Pôvodné OWL axiómy zostávajú v zdrojovom súbore.

## Vyhľadávanie

| Časť | Implementácia |
| --- | --- |
| Predvýber športu | Používateľský filter alebo rozpoznaný explicitný názov športu v otázke; pri porovnaní zostanú oba športy. |
| Lexikálne hľadanie | BM25, parametre k1 = 1.5 a b = 0.75; normalizácia diakritiky, stop slová, malý slovník SK/EN, zvýhodnenie nadpisov a explicitného názvu modelového jedinca. |
| Sémantické hľadanie | Embeddings cez Ollama `/api/embed`; predvolene EmbeddingGemma. |
| Podobnosť | Skalárny súčin normalizovaných vektorov, teda kosínusová podobnosť. |
| Spojenie poradí | Reciprocal Rank Fusion so skóre `sum(1 / (60 + poradie))`. |
| Výber kontextu | Predvolene 6 úryvkov; najviac dva z rovnakej PDF strany. |

Pre EmbeddingGemma sa používajú odlišné vstupné prefixy pre dokument a otázku podľa modelovej karty: dokument má titulok a text, otázka označenie úlohy vyhľadávania. Obe strany musia používať rovnaký embeddingový model. V indexe sa uchováva aj digest modelu; zmena modelu alebo jeho verzie vyžaduje nový index.

Texty a metadáta sú uložené v `data/index/chunks.jsonl`, vektory po vytvorení v `embeddings.npy` a stav v `index_meta.json`. Kontrolný súčet zahŕňa aktuálne zdroje a parametre delenia. Nový index sa zverejní až po úspešnom dokončení; prerušenie embeddings neprepíše pôvodný funkčný index.

Ak otázka obsahuje presný identifikátor pomenovaného jedinca, napríklad Adam_Novak, jeho záznam dostane prednosť aj po spojení poradí. Samotné zvýhodnenie v BM25 nestačilo: RRF pracuje s poradím a mohlo tento záznam odsunúť mimo vybraného kontextu.

## Tok otázky

```mermaid
flowchart TD
    Q["Otázka"] --> B["BM25"]
    Q --> E["Embedding otázky"]
    I["Index PDF a OWL"] --> B
    I --> V["Vektorové hľadanie"]
    E --> V
    B --> R["Spojenie poradí RRF"]
    V --> R
    R --> L["Miestny jazykový model"]
    L --> A["Odpoveď a citácie"]
```

## Generovanie a citácie

Model odpovedí je predvolene `qwen3:4b`; možno ho zmeniť v bočnom paneli a uložiť bez úpravy zdrojového kódu. Model dostane systémový pokyn a čitateľné dôkazy S1, S2 a podobne; aktuálna otázka a pokyn na odpoveď nasledujú za dôkazmi. Dostane pokyn odpovedať iba zo zdrojov, rozlišovať verzie a pri nedostatku informácií to oznámiť. Predvolený kontext je 8192 tokenov a limit odpovede 900 tokenov. Pre rodinu Qwen3 v režime think=false sa od verzie 2026-12-11.2 používajú odporúčané parametre temperature=0.7, top_p=0.8, top_k=20, min_p=0. Pre ostatné modely zostáva teplota 0.1.

Prvý pokus žiada priamo odpoveď po slovensky s citáciami [S1], [S2] a podobne; parameter format sa v API neposiela. Program z textu vyberie citované identifikátory a vytvorí internú štruktúru `answer`, `sources`, `insufficient_evidence`. Ak model aj tak vráti JSON, vie ho tiež spracovať. Pri neplatnom obsahu sa druhý pokus vykoná v čerstvej dvojici system/user správ s explicitnou JSON schémou v prompte aj v parametri format. Chybná odpoveď sa do nového dialógu nevkladá. Používa sa stále rovnaký zvolený model.

Program overí, že citácie označujú skutočne poskytnuté úryvky. Pri nedostatku dôkazov zobrazí štandardnú správu. Kontrola identifikátorov citácií sama osebe nedokazuje pravdivosť každej vety; odpovede treba posúdiť oproti pôvodným zdrojom.

Verzia 2026-12-14.2 pridáva dva ohraničené postupy v `grounding.py`. Pri otázke na cenu vyžaduje v kontexte sumu s podporovanou menou a text o požadovanom predmete. Ak je v otázke presne pomenovaný modelový jedinec, cena musí patriť tomuto jedincovi. Pri slove dnes sa vyžaduje explicitný dnešný dátum v ISO alebo číselnom slovenskom zápise; intervaly platnosti sa automaticky nevyhodnocujú. Bez týchto podkladov sa zobrazí nedostatok informácií bez volania LLM. Ak podklady existujú, číselná suma a mena odpovede sa porovnajú s príslušnými citovanými pasážami. Pri nezhode možno zobraziť priamo pasáž. Toto nie je všeobecná sémantická kontrola všetkých finančných tvrdení.

Pri číslovaných pravidlách modul hľadá pravidlo zodpovedajúce vecným slovám otázky, označenú výnimku a súvisiace odkazy, ktoré sú tiež prítomné v dodanom kontexte. Číselné veličiny s jednotkami z týchto ustanovení sa porovnajú s odpoveďou. Pri chýbajúcej podmienke alebo neplatnom výstupe sa môže vrátiť doslovný výber pravidla aj dohľadaného súvisiaceho ustanovenia, s citáciami a viditeľným označením tohto postupu. Hodnoty sa čítajú zo zdroja, nejde o pripravené odpovede na volejbalové otázky. Kontrola nezaručuje zachytenie každej výnimky ani každej nesprávnej interpretácie; závisí od znenia a dohľadania oboch ustanovení.

Odpoveď dlhšia ako 200 slov a výstup označený API ako nedokončený sa odmietajú. Chybný obsah môže viesť k opravnému pokusu alebo k označenému výberu podkladov; chyby pripojenia sa neopakujú ako oprava obsahu. Identifikátory zdrojov z JSON sa doplnia aj do zobrazeného textu, ak v ňom chýbajú.

Od aktualizácie 11. 12. 2026 sa odmieta aj výstup zhodný s otázkou po odstránení citácií, diakritiky a interpunkcie. Ak nie je dostupný jednoznačný explicitný fakt z ontológie, odošle sa jeden opravný pokyn. Pri druhom neplatnom výstupe sa zobrazí chyba; otázka sa neprezentuje ako hotová odpoveď.

Pri dvoch neplatných výstupoch je v rozhraní dostupná diagnostika: zvolený model, otázka, poskytnuté identifikátory zdrojov a texty oboch pokusov po odstránení označených služobných blokov. Nie je to dôkaz správnosti odpovede. Používateľka môže diagnostiku stiahnuť ako JSON. V bočnom paneli sa zobrazuje verzia aplikácie, aby bolo možné overiť nainštalovanie aktualizácie.

Od verzie 2026-12-14.1 sa oddelené pole `message.thinking` nepoužíva ako odpoveď. Modul `output.py` odstraňuje inline bloky `<think>...</think>`, prefix pred osamelým `</think>` a obsah nedokončeného označeného bloku. Pri JSON výstupe čistí aj pole answer bez poškodenia obalu. Čistenie prebehne pred kontrolou citácií: citácia zo služobného bloku sa nezapočíta ako podklad konečnej odpovede. Ak zostane iba prázdny text, nepovažuje sa za platnú odpoveď. História a export diagnostiky používajú rovnaké čistenie. Ide o obsluhu označeného formátu výstupu; ľubovoľný text bez markerov sa týmto postupom automaticky nerozpoznáva ako služobný blok.

Pre úzky okruh jednoduchých otázok modul `facts.py` číta explicitné tvrdenia `jeClenomTimu`, `konaSaNa`, `vek` a `trenujeTim` z nájdených záznamov jedincov. Ak LLM vráti neplatný obsah, odmietne odpovedať napriek prítomnému faktu alebo vynechá očakávanú hodnotu, vytvorí sa veta z tohto tvrdenia a uvedie sa skutočný identifikátor zdroja. Rozhranie ju označí ako odpoveď overenú z explicitného tvrdenia ontológie. Mená ani tímy nie sú uložené v zozname hotových odpovedí. Historické a záporné otázky týmto postupom nevyhodnocujeme; neodvodzujú sa ani chýbajúce výsledky zápasov. Ide o obmedzený postup pre explicitné fakty, nie o všeobecnú kontrolu pravdivosti výstupu modelu alebo OWL reasoner.

Pod odpoveďou sa zobrazujú nájdené úryvky, ich pôvod a použitá verzia. PDF stranu možno zobraziť a celý dokument stiahnuť. Pri chýbajúcej Ollama môže používateľ pracovať v režime Iba úryvky. Každá otázka sa spracuje samostatne; zobrazená história sa neposiela do nového promptu.

## Štruktúra kódu

| Súbor | Zodpovednosť |
| --- | --- |
| `app.py` | Slovenské webové rozhranie, nastavenia, výsledky a náhľad PDF. |
| `sport_rag/config.py` | Nastavenia a ich uloženie. |
| `sport_rag/knowledge.py` | Extrakcia, delenie textu, index, BM25 a hybridný retriever. |
| `sport_rag/ontology.py` | Čítanie explicitných údajov z OWL. |
| `sport_rag/ollama_client.py` | HTTP rozhranie Ollama a kontrola vektorov. |
| `sport_rag/answer.py` | Čitateľný kontext, textová odpoveď, kontrola citácií a opakovania otázky, čerstvý opravný pokus s JSON schémou a diagnostika. |
| `sport_rag/facts.py` | Záložná odpoveď z explicitných tvrdení dohľadaných jedincov OWL. |
| `sport_rag/output.py` | Oddelenie konečnej odpovede od inline blokov think pred validáciou a zobrazením. |
| `sport_rag/grounding.py` | Obmedzené kontroly doložených cien, jednotiek a dohľadaných odkazov na výnimky; doslovný výber podkladov. |
| `evaluate.py` | Meranie nájdenia očakávaných zdrojov, voliteľne tvorba odpovedí. |

## Overenie a jeho hranice

Konkrétne výsledky sú v `reports/OVERENIE_SK.md` a `reports/evaluation_lexical.json`. Metrika nájdenia zdroja medzi prvými piatimi výsledkami znamená, že sa našiel aspoň jeden očakávaný dokument alebo prvok ontológie. Nie je to presnosť odpovede, precision@5 ani overenie všetkých podstatných pasáží.

Programové testy kontrolujú pôvod strán, explicitné fakty OWL, normalizáciu slovenčiny, zmenu zdrojov, zmenu embeddingového modelu, zachovanie indexu pri chybe, citácie, API kontrakt a ovládanie webu. API test používa simulovaný HTTP server. Skutočná inferencia LLM a skutočné embeddings sa v prípravnom prostredí nespustili, preto ich kvalita nie je vykázaná ako zmeraný výsledok.

Aktualizáciu overujú aj regresné testy opakovania otázky, explicitných hodnôt ontológie a zachovania pomenovaného jedinca pri nepriaznivom sémantickom poradí. Simulované odpovede modelu slúžia na reprodukciu chyby; nepredstavujú meranie Qwen. Aktuálny protokol je v `reports/OPRAVA_2026_12_11_SK.md`.

Verziu 2026-12-11.2 overilo 30 programových testov vrátane prenosu skutočnej pasáže STZ, textového režimu API, zmeny formátu pri oprave a zobrazenia diagnostiky v rozhraní. Protokol `reports/OPRAVA_GENEROVANIA_SK.md` zachytáva tento stav pred neskorším používateľským overením.

Používateľka 14. 12. 2026 poskytla lokálne výstupy pre tím Adam_Novak, termín tenisovej sezóny STZ a chýbajúci počet gólov. Obsah konečných odpovedí bol v týchto troch prípadoch správny; prvé dva výstupy však zobrazovali služobný text. Protokol `reports/VYSTUP_2026_12_14_SK.md` oddeľuje toto pozorovanie od programových testov čistenia. Číslo lokálne nainštalovanej verzie ani názov modelu v okamihu týchto troch odpovedí neboli nezávisle potvrdené. Nejde o meranie všeobecnej presnosti LLM. Aktuálnu verziu 2026-12-14.1 overilo 39 programových testov; lokálne zobrazenie po tejto poslednej oprave treba ešte potvrdiť.

Neskoršie snímky šiestich odpovedí ukazujú zvolený model qwen3:4b: štyri odpovede boli správne, cena vstupenky bola nepodložená a odpoveď o sete neúplná. Prvá dlhá volejbalová odpoveď nebola dokončená; úspešnejší opakovaný pokus nenahrádza výsledok prvej skúšky. Verziu 2026-12-14.2 overilo 51 programových testov vrátane odmietnutia ceny v rozhraní, zachovania doloženej ceny, zmeny hodnôt v testovacom zdroji a doplnenia súvisiacich ustanovení. Tieto testy používajú riadené výstupy modelu; ich úspech nie je meraním presnosti skutočnej LLM. Lokálne zopakovanie testov po tejto aktualizácii je ešte potrebné.

Po inštalácii Ollama treba vytvoriť sémantický index, overiť odpovede na pripravených otázkach a manuálne skontrolovať ich súlad so zdrojmi. Negatívne otázky Q14 a Q15 overujú správanie pri chýbajúcich výsledkoch a cenách. Tieto odpovede sa majú preveriť so skutočnou zvolenou LLM.

## Reprodukcia

```bash
python build_index.py --lexical-only
python evaluate.py --lexical
python -m unittest discover -s tests -v
```

Po inštalácii a spustení Ollama:

```bash
python setup_models.py
python build_index.py
python evaluate.py --generate
python -m streamlit run app.py
```

Výstupy posledného príkazu vyhodnotenia treba manuálne posúdiť. `--generate` samo osebe neprideľuje odpovediam známku správnosti.

## Odborné odkazy

- [RAG workflow - Databricks](https://www.databricks.com/blog/rag-workflow)
- [Ollama: embeddings API](https://docs.ollama.com/api/embed)
- [Ollama: chat API](https://docs.ollama.com/api/chat)
- [EmbeddingGemma - modelová karta Google](https://huggingface.co/google/embeddinggemma-300m)
- [Qwen3 4B v Ollama](https://ollama.com/library/qwen3:4b)
- [Qwen3-4B - oficiálna modelová karta a parametre generovania](https://huggingface.co/Qwen/Qwen3-4B)
- [Streamlit: testovanie aplikácie](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest)

Športové pramene sú samostatne uvedené v inventári PDF s dátumom prístupu 25. 11. 2026.
