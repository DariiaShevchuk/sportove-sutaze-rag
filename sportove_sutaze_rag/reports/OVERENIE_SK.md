# Overenie implementácie - 25. 11. 2026

| Kontrola | Výsledok |
| --- | --- |
| Načítanie skutočného korpusu | 10 PDF, 867 strán a pôvodný OWL úspešne načítané. |
| Príprava úryvkov | 1938 záznamov vrátane 74 záznamov ontológie. |
| Programové testy | 12 úspešných, 0 neúspešných. |
| Webové ovládanie cez Streamlit AppTest | Vyhľadanie modelového jedinca a uloženie vlastného názvu modelu overené. |
| HTTP štart Streamlit | Lokálny server odpovedal na kontrolu zdravia stavom 200 a textom ok. |
| Vyhľadanie očakávaného zdroja BM25 | 13 z 13 podporených otázok malo aspoň jeden očakávaný zdroj medzi prvými piatimi úryvkami. |
| Konkrétny dôkaz pre základnú otázku | Otázka o štandardnom hracom čase futbalu vyhľadala ako prvý úryvok pravidlo na fyzickej strane 75 PDF01. |
| Kontrola API Ollama | Požiadavky embed/chat, prefixy, rozmery vektorov a zmena modelu overené so simulovaným serverom. |
| Skutočné embeddings a generovanie | Vyžadujú lokálnu Ollama a modely na cieľovom počítači; v prípravnom prostredí sa nevykonali. |
| Spúšťanie na Windows | Súbory BAT pripravené; overovanie implementácie prebehlo na Linuxe s Pythonom 3.12. |

Metrika nájdenia zdroja nie je presnosť odpovede ani precision@5. Dve negatívne otázky sa do miery nájdenia zdroja nezapočítavajú. Simulovaný server netestuje jazykové schopnosti, kvalitu sémantických embeddings ani vernosť odpovedí skutočnej LLM.

Po lokálnom spustení treba vytvoriť sémantický index a vykonať `python evaluate.py --generate`. Vytvorené odpovede treba manuálne porovnať s konkrétnymi pasážami a osobitne preveriť správanie pri chýbajúcich údajoch. Doterajšie meranie je v `evaluation_lexical.json`, prostredie a rozsah testov v `verification.json`.
