# Vysvetlenie a príprava na obhajobu

## Čo máš vedieť vysvetliť

| Pojem | Po slovensky | Українською |
| --- | --- | --- |
| RAG | Model tvorí odpoveď s využitím nájdených podkladov. | Модель формулює відповідь, спираючись на знайдені матеріали. |
| Úryvok / chunk | Menšia časť dokumentu s identifikátorom a stranou. | Невеликий фрагмент документа зі збереженим джерелом і сторінкою. |
| Embedding | Číselný vektor zachytávajúci význam textu. | Числовий вектор, який представляє зміст тексту. |
| BM25 | Metóda vyhľadávania podľa slov a ich významnosti v korpuse. | Пошук за словами з урахуванням частоти та рідкісності слова в корпусі. |
| Kosínusová podobnosť | Miera podobnosti smeru dvoch vektorov. | Міра схожості напрямків двох векторів. |
| RRF | Spojenie poradí z dvoch vyhľadávačov. | Об’єднання порядків результатів двох пошуків. |
| Ontológia | Triedy, vzťahy a jedinci modelu športových súťaží. | Класи, зв’язки та об’єкти моделі спортивних змагань. |
| Citácia | Odkaz na použitý úryvok a jeho pôvod. | Посилання на використаний уривок та його походження. |

## Text po úspešnom lokálnom spustení

Nasledujúci text použi až po tom, čo na svojom počítači spustíš Ollama, vytvoríš sémantický index a overíš odpovede. Názov modelu uprav podľa skutočne zvolenej hodnoty v aplikácii.

> Vytvorila som lokálnu RAG aplikáciu na tému Športové súťaže. Použila som desať PDF s pravidlami a súťažnými poriadkami a ontológiu z prvého zadania. Texty som rozdelila na menšie úryvky a zachovala som informáciu o zdrojovom dokumente a strane.
>
> Pri otázke systém vyhľadá relevantné úryvky pomocou BM25 a sémantických vektorov. Výsledky spojí metódou Reciprocal Rank Fusion. Nájdený kontext potom poskytne lokálnemu jazykovému modelu, ktorý vytvorí odpoveď po slovensky s citáciami. V rozhraní si môžem otvoriť pôvodnú stranu PDF a overiť odpoveď.
>
> Ontológiu používam cez textový export jej explicitných tried, vzťahov a ukážkových jedincov. Modelové tímy a osoby označujem ako fiktívne príklady. Kvalitu odpovedí posudzujem oproti dokumentom; samotné nájdenie správneho dokumentu ešte nezaručuje správnu odpoveď.
>
> Aplikácia kontroluje aj opakovanie otázky namiesto odpovede. Pri jednoduchom explicitnom vzťahu z ontológie dokáže po zlyhaní výstupu modelu zostaviť odpoveď priamo z dohľadaného tvrdenia. Taký výsledok je v rozhraní označený a má citáciu.

**Українською:** ти створила локальний застосунок, який спочатку знаходить потрібні фрагменти у десяти PDF та онтології, а потім передає їх моделі. BM25 шукає за словами, embeddings - за змістом, RRF поєднує результати. Джерела можна перевірити на оригінальній сторінці. Навчальні приклади з онтології відділяються від офіційних правил.

## Čo ukázať na obhajobe

1. Zoznam desiatich PDF a pôvodný súbor OWL.
2. Názvy skutočne spustených modelov a stav sémantického indexu.
3. Otázku o pravidlách futbalu a pôvodnú stranu 75 v PDF01.
4. Otázku o Adam_Novak a odpoveď z ontológie s označením fiktívneho príkladu.
5. Otázku o tenisovej sezóne a článok 3 z PDF05.
6. Otázku na chýbajúci výsledok alebo cenu; model má oznámiť nedostatok údajov.
7. Výsledky vlastného lokálneho overenia a prípady, v ktorých odpoveď nebola správna.

## Otázky, ktoré môže položiť vyučujúci

**Prečo máš dve modelové nastavenia?** Embeddingový model tvorí vektory na vyhľadávanie. Jazykový model z nájdeného kontextu formuluje odpoveď.

**Ako sa používa ontológia?** Čítajú sa explicitné deklarácie a tvrdenia z RDF/XML a ukladajú sa ako textové záznamy s URI. Nejde o OWL reasoner ani SPARQL systém.

**Je odpoveď o Adam_Novak vopred napísaná?** Nie. Názov tímu sa číta z tvrdenia `jeClenomTimu` v indexovanej ontológii. Rovnaký postup funguje aj pre iné nájdené osoby. Ak zmením údaj v OWL, po opätovnom vytvorení indexu sa zmení aj podklad odpovede. Model sa zavolá; pri chybnom výstupe možno pre jednoduchý podporovaný vzťah použiť priamo tento fakt. Українською: відповідь береться зі зв’язку в онтології; у коді немає заготовленого «Adam → FK_Mesto».

**Prečo si delila PDF?** Menšie úryvky umožňujú vybrať konkrétny relevantný text a dodržať obmedzenú veľkosť kontextu modelu. Prekrytie pomáha zachovať informácie pri hraniciach úryvkov.

**Čo presne znamená úspešnosť vyhľadania zdroja?** Aspoň jeden očakávaný dokument alebo prvok ontológie bol medzi prvými piatimi úryvkami. Nie je to meranie správnosti vygenerovanej odpovede.

**Môže systém uviesť nesprávnu odpoveď aj s citáciou?** Áno. Preto sa kontroluje súlad tvrdenia s konkrétnou pasážou. Kontrola identifikátorov zabraňuje neexistujúcim citáciám, nie všetkým nesprávnym interpretáciám.

**Čo sa zmenilo pri chybe s tenisovou sezónou?** Vyhľadávanie našlo správnu pasáž, ale model zopakoval otázku. Oddelila som preto výsledok vyhľadávania od hodnotenia odpovede. V novej verzii sa najprv generuje obyčajný text s citáciami; pri chybe nasleduje čerstvý pokus s JSON schémou. Testy rozhrania a protokolu sú automatizované, úspech skutočnej LLM treba overiť lokálne. Українською: знайдений правильний PDF ще не гарантує правильної відповіді; результат після оновлення треба повторно перевірити у своєму застосунку.

**Prečo sa v aplikácii nemá zobrazovať text pred `</think>`?** Je to služobná časť výstupu modelu, oddelená od konečnej odpovede. Aplikácia odstraňuje označené bloky pred kontrolou citácií a zobrazením. Українською: користувач бачить коротку відповідь; посилання зі службового тексту не вважаються цитатами кінцевої відповіді.

**Ako si riešila vymyslenú cenu a neúplné pravidlo?** Pri cene vyžadujem sumu, menu a správny predmet v dôkazoch. Ak chýbajú, aplikácia oznámi nedostatok informácií. Pri číslovaných pravidlách s dohľadaným odkazom na výnimku vie zobraziť obe ustanovenia priamo zo zdroja, ak model vynechá číselnú podmienku. Tento postup je označený ako doslovný výber; nie je to všeobecné logické overovanie všetkých odpovedí. Українською: перевірка відсікає непідтверджені ціни; для знайденого правила з винятком може показати точні цитати з PDF. Числа не заготовлено в коді.
