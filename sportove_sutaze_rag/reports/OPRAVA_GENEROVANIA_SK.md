# Generovanie nad PDF — verzia 2026-12-11.2

Používateľský test otázky „Kedy sa začína a končí tenisová sezóna podľa Súťažného poriadku STZ?“ skončil opakovaním otázky v dvoch pokusoch. Používateľka následne poskytla zdroj S1: článok 3 na fyzickej strane 1 PDF05 obsahuje začiatok 1. októbra predchádzajúceho a koniec 30. septembra kalendárneho roku. V tomto prípade bolo vyhľadávanie správne a generovanie zlyhalo. Presná vnútorná príčina správania LLM z tohto pozorovania nevyplýva.

## Úpravy

- Dôkazy sú v prompte čitateľne označené; otázka a pokyn na odpoveď sú za nimi.
- Prvý pokus žiada obyčajnú slovenskú odpoveď s citáciami; parameter format sa neposiela.
- Opravný pokus vytvorí čerstvú konverzáciu s JSON schémou. Neobsahuje predchádzajúcu chybnú odpoveď.
- Qwen3 používa odporúčanie non-thinking režimu: temperature=0.7, top_p=0.8, top_k=20, min_p=0. Nejde o dôkaz, že pôvodná teplota bola príčinou konkrétnej chyby.
- Neplatná odpoveď sa odmieta aj naďalej. Pri opakovanom zlyhaní sú dostupné surové texty odpovedí a názov zvoleného modelu.
- Funkčný postup pre explicitné fakty ontológie zostal zachovaný. Neboli doplnené pripravené odpovede na otázky o konkrétnych PDF.
- Hlavná aplikácia a index používajú súčasný import pymupdf namiesto zastaraného importu fitz.

## Overenie

| Kontrola | Výsledok |
| --- | --- |
| Programové testy vrátane API kontraktu a Streamlit AppTest | 30 úspešných, 0 neúspešných. |
| Skutočný zdroj STZ v zostavenom prompte | Úryvok s oboma dátumami je celý prítomný pred otázkou. |
| Opravný pokus po simulovanom opakovaní otázky | Nová konverzácia; zmenený formát; bez kopírovania chybného výstupu. |
| Citácia neexistujúceho zdroja a druhé opakovanie otázky | Odmietnuté; diagnostika je dostupná v rozhraní. |
| Odmietnutie otázky pri chýbajúcich podkladoch | Štandardná správa, bez vymyslených výsledkov. |
| BM25: očakávaný zdroj medzi prvými piatimi | 13 z 13 otázok s dostupným zdrojom. |
| PDF, OWL, metadáta zdrojov a uložený textový index | Zachované; zmena nevyžaduje nový sémantický index. |
| Skutočná inferencia lokálnej LLM po aktualizácii | Zatiaľ neoverená; opakovanie používateľského testu je potrebné. |

Programové testy používajú simulované výstupy modelu. Zistenie pasáže v prompte ani úspešnosť nájdenia zdroja nie sú meraním správnosti odpovede skutočnej LLM. Negatívne otázky sa do miery nájdenia zdroja nezapočítavajú.

## Podklady rozhodnutia

- [Oficiálna modelová karta Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B)
- [Ollama: chat API](https://docs.ollama.com/api/chat)
- [Ollama: structured outputs](https://docs.ollama.com/capabilities/structured-outputs)

Postup inštalácie a lokálnej kontroly: `OPRAVA_UA.md`. Pôvodný protokol `OPRAVA_2026_12_11_SK.md` zachytáva predchádzajúcu opravu ontológie; neuvádza výsledok tejto novej kontroly LLM.
