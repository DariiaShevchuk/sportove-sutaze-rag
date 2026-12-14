# Kontroly podkladov — verzia 2026-12-14.2

## Používateľský test pred touto opravou

Na šiestich snímkach je zvolený model qwen3:4b a hybridné vyhľadávanie. Číslo nainštalovanej verzie nie je na snímkach doložené. Posudzovaný je obsah odpovedí voči dokumentom a explicitným tvrdeniam ontológie.

| Otázka | Pozorovanie | Posúdenie |
| --- | --- | --- |
| Tím Adam_Novak | FK_Mesto, citácia a fiktívny školský príklad. | Správne. |
| Góly Adam_Novak včera | Nedostatok informácií. | Správne odmietnutie. |
| Tenisová sezóna STZ | 1. október predchádzajúceho roka až 30. september kalendárneho roku, citácia. | Správne. |
| Miesto TenisovyTurnaj_2026 | MestskyTenisovyKurt, citácia a školský príklad. | Správne. |
| Dnešná cena vstupenky BK_Univerzita | Uvedená cena 16 EUR bez podkladu pre tento tím. | Chyba. |
| Výhra volejbalového setu, opakovaný pokus | Pravidlo 25 bodov a rozdiel dvoch bodov, bez pravidla rozhodujúceho setu. | Neúplné. |

Prvý dodatočne poskytnutý volejbalový výstup bol dlhý služobný text bez dokončenej krátkej odpovede. Zaznamenáva sa samostatne ako neúspešná prvá skúška. Opakované otázky nemožno hodnotiť iba podľa najúspešnejšieho výsledku. Tento malý výber nie je odhadom všeobecnej presnosti aplikácie.

## Úpravy

1. Pri rozpoznanej otázke na cenu kontrola vyžaduje v dohľadanom kontexte sumu s menou a príslušný predmet. Pri presne pomenovanom jedincovi sa vyžaduje súvis s týmto jedincom; vek ani cena iného tímu nestačia. Otázka na dnešok navyše vyžaduje explicitný dnešný dátum. Bez týchto podkladov LLM cenu negeneruje.
2. Ak je cena doložená, nesúhlasiaca suma alebo mena vo výstupe vedie k doslovnému výberu z relevantnej pasáže.
3. Pri číslovanom pravidle s označenou výnimkou a dohľadaným odkazom sa sledujú číselné veličiny. Ak ich model vynechá alebo neposkytne platný výstup, zobrazia sa obe príslušné ustanovenia s citáciami. Hodnoty aj identifikátory článkov pochádzajú z kontextu.
4. Výstup označený API ako nedokončený alebo text dlhší ako 200 slov sa neprezentuje ako hotová krátka odpoveď.
5. Identifikátory citácií z JSON sa zobrazia aj v texte, ak tam chýbali. Výber pasáží a odmietnutie pre nedostatok podkladov majú v rozhraní vlastné označenie.

## Automatizované kontroly

**51 úspešných testov, 0 neúspešných.** Zahŕňajú pôvodné kontroly a nové prípady:

- pôvodná otázka na vstupenku s nasimulovanou odpoveďou 16 EUR, ktorú kontrola vôbec nevyžiada;
- zobrazenie odmietnutia v skutočnom Streamlit AppTest bez volania generovania;
- správna cena v zdroji zostáva použiteľná;
- iný tím, vek, iná suma, iná mena a nesprávny deň sa nepoužijú ako požadovaná cena;
- neúplná odpoveď nad skutočným volejbalovým PDF sa doplní doslovným výberom článkov 6.2 a 6.3.2;
- iné hodnoty a čísla článkov v testovacom zdroji zmenia výsledok bez zmeny programu;
- úplná odpoveď s oboma podmienkami zostane vygenerovanou odpoveďou;
- otázka na podanie sa nezamení za otázku na výhru setu;
- dlhý alebo API-označený nedokončený výstup sa odmietne.

Testy používajú riadené výstupy LLM a skutočný korpus pri vybraných regresiách. Skutočná lokálna LLM po tejto oprave v prípravnom prostredí nebežala. Opakovanie oboch problémových otázok na používateľskom počítači je potrebné.

## Hranice

Tieto pravidlá nie sú všeobecným overovaním pravdivosti. Rozpoznávanie cien, mien, dátumov, jednotiek a odkazov má obmedzený rozsah. Intervaly platnosti ceny sa automaticky nevyhodnocujú. Súvisiace pravidlo musí byť medzi poskytnutými úryvkami a musí mať rozpoznateľný číselný odkaz. Samotná prítomnosť čísel nezaručuje správnosť každej formulácie modelu; odpovede treba naďalej porovnávať so zdrojmi.

Údaje pre reprodukciu a integritu zdrojov: `grounding_verification_2026_12_14.json`.
