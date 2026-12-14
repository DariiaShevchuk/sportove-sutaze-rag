"""Obmedzené kontroly cien a číselných pravidiel s odkazom na výnimku.

Hodnoty sa vždy čítajú z poskytnutých úryvkov. Neobsahuje odpovede na
konkrétne otázky ani konštanty s počtom bodov zo športových predpisov.
"""

from datetime import date
from decimal import Decimal, InvalidOperation
import re
from .knowledge import fold, tokens


_MONEY = re.compile(r"(?<!\w)(\d+(?:[ \u00a0]\d{3})*(?:[.,]\d+)?)\s*(€|EUR\b|eur(?:o|a|á)?\b|USD\b|\$|Kč|CZK\b)", re.I)
_RULE = re.compile(r"(?m)^\s*(\d+(?:\.\d+)+)\.?\s+(?=[^\d\s])")
_EXCEPTION = re.compile(r"\b(?:okrem|vynim\w*)\b")


def money_values(text):
    values = set()
    for match in _MONEY.finditer(text):
        raw = re.sub(r"\s", "", match.group(1)).replace(",", ".")
        try:
            amount = str(Decimal(raw).normalize())
        except InvalidOperation:
            continue
        unit = match.group(2).casefold()
        currency = "EUR" if unit == "€" or unit.startswith("eur") else "USD" if unit in {"usd", "$"} else "CZK"
        values.add((amount, currency))
    return values


def is_price_question(question):
    return bool(re.search(r"\b(?:cen\w*|stoji\w*|vstupn\w*|vstupenk\w*|poplat\w*|startovn\w*)\b", fold(question)))


def price_evidence(question, context, as_of=None):
    """Vyžaduje sumu, menu a správny predmet; pri dnes aj dnešný dátum.

    Pri presne pomenovanom jedincovi musí cena patriť tomuto jedincovi.
    Poplatok alebo vek inej osoby preto nie je dôkazom ceny jej vstupenky.
    """
    q = fold(question)
    targets = [fold(item["entity"]) for item in context if item.get("entity")
               and " " + fold(item["entity"]) + " " in " " + q + " "]
    ticket = bool(re.search(r"\bvstup(?:enk|n)\w*\b", q))
    topic = re.compile(r"\bvstup(?:enk|n)\w*\b" if ticket else r"\b(?:cen\w*|stoji\w*|poplat\w*|startovn\w*)\b")
    today = as_of or date.today()
    date_patterns = [today.isoformat(), f"{today.day}.{today.month}.{today.year}",
                     f"{today.day:02}.{today.month:02}.{today.year}"]
    evidence = []
    for item in context:
        text = " ".join(item["text"].split())
        for match in _MONEY.finditer(text):
            window = text[max(0, match.start() - 180):min(len(text), match.end() + 180)]
            normalized = fold(window)
            if not topic.search(normalized):
                continue
            same_entity = item.get("entity") and fold(item["entity"]) in targets
            if targets and not same_entity and not any(" " + target + " " in " " + normalized + " " for target in targets):
                continue
            if re.search(r"\b(?:dnes|today)\b", q) and not any(pattern in window.replace(" ", "") for pattern in date_patterns):
                continue
            evidence.append({"source_id": item["source_id"], "text": window,
                             "amounts": money_values(window)})
    return evidence


def price_answer_supported(answer, sources, evidence):
    claims = money_values(answer)
    supported = {value for item in evidence if item["source_id"] in sources for value in item["amounts"]}
    return bool(claims) and claims <= supported


def _root(word):
    if word.startswith(("vyhr", "vitaz")):
        return "vitaz"
    if re.fullmatch(r"set(?:u|e|y|ov|om|och|mi)?", word):
        return "set"
    return word[:4] if len(word) > 4 else word


def _quantities(text):
    words = fold(text).split()
    numbers = {"dva": "2", "dve": "2", "dvoch": "2", "tri": "3", "troch": "3",
               "styri": "4", "styroch": "4", "pat": "5", "piaty": "5", "piateho": "5"}
    result = set()
    for first, second in zip(words, words[1:]):
        value = first if first.isdecimal() else numbers.get(first)
        if value:
            for root in ["bod", "minut", "sekund", "hrac", "set", "metr"]:
                if second.startswith(root):
                    result.add((value, root))
                    break
    return result


def related_rule_evidence(question, context):
    """Nájde relevantné číslované pravidlo a jeho dohľadané odkazy.

    Vyžaduje zhodu vecných slov otázky. Nepoužíva konkrétny názov športu,
    číslo článku ani číselné hodnoty platné pre jednu súťaž.
    """
    ignored = ("pravid", "sutazn", "poriad", "volejb", "basket", "futbal", "tenis", "plav", "atlet")
    core = {_root(word) for word in tokens(question) if len(word) >= 3 and not word.isdecimal()
            and word not in {"kolko", "treba", "kedy", "plati", "podmienky"}
            and not word.startswith(ignored)}
    if not core:
        return []
    sections = {}
    for item in context:
        if item["kind"] != "pdf":
            continue
        matches = list(_RULE.finditer(item["text"]))
        for number, match in enumerate(matches):
            end = matches[number + 1].start() if number + 1 < len(matches) else len(item["text"])
            text = " ".join(item["text"][match.start():end].split())
            key = (item.get("doc_id") or item["title"], match.group(1))
            if key not in sections or len(text) > len(sections[key]["text"]):
                sections[key] = {"source_id": item["source_id"], "text": text, "rule_id": match.group(1)}
    for (doc_id, rule_id), item in sections.items():
        text = fold(item["text"])
        roots = {_root(word) for word in tokens(item["text"])}
        if not core <= roots or not _EXCEPTION.search(text) or not _quantities(item["text"]):
            continue
        links = [ref for group in re.findall(r"\(([^)]*)\)", item["text"])
                 for ref in re.findall(r"\b\d+(?:\.\d+)+\b", group)]
        related = [sections[(doc_id, ref)] for ref in dict.fromkeys(links)
                   if ref != rule_id and (doc_id, ref) in sections and _quantities(sections[(doc_id, ref)]["text"])]
        if related:
            return [item] + related
    return []


def covers_rule_quantities(answer, evidence):
    required = {value for item in evidence for value in _quantities(item["text"])}
    return required <= _quantities(answer)


def source_extract(evidence):
    """Doslovný výber s citáciami, transparentne označený mimo LLM výstupu."""
    selected, seen = [], set()
    for item in evidence:
        key = (item["source_id"], item["text"])
        if key not in seen:
            seen.add(key)
            selected.append(item)
    answer = "Podľa nájdených ustanovení:\n\n" + "\n\n".join(
        f"> {item['text']} [{item['source_id']}]" for item in selected)
    return {"answer": answer, "sources": list(dict.fromkeys(item["source_id"] for item in selected)),
            "insufficient_evidence": False, "answer_method": "source_extract"}
