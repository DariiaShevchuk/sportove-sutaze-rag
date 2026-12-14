"""Overenie jednoduchých vzťahov z dohľadaných explicitných údajov OWL.

Hodnoty sa čítajú z indexovaných tvrdení, nie zo zoznamu hotových odpovedí.
Podporované sú členstvo v tíme, miesto konania, vek a tréner tímu.
"""

import re
from .knowledge import fold


def _mentioned(identifier, question):
    normalized = fold(identifier)
    return bool(normalized) and " " + normalized + " " in " " + question + " "


def explicit_fact_answer(question, hits):
    normalized = fold(question)
    # Tvrdenie modelu nemá časovú históriu; neodpovedáme ním na historický stav.
    if re.search(r"\b(?:vcera|dnes|zajtra|minuly|minulom|predvlani|vlani)\b", normalized):
        return None
    if re.search(r"\b(?:nie|nepatr\w*|netren\w*|nekon\w*|bol|bola|boli|kedysi)\b", normalized):
        return None
    if re.search(r"\b(?:kto|ktory trener)\b", normalized) and re.search(r"\btrenuj\w*\b", normalized):
        predicate, inverse, kind = "trenujeTim", True, "coach"
    elif re.search(r"\bkde\b", normalized) and re.search(r"\b(?:kona|konaju|konanie)\b", normalized):
        predicate, inverse, kind = "konaSaNa", False, "venue"
    elif re.search(r"\bkolko\s+rok\w*\b|\baky\s+vek\b", normalized):
        predicate, inverse, kind = "vek", False, "age"
    elif re.search(r"\b(?:ktor\w*|ak\w*)\s+(?:tim\w*|druzstv\w*)\b", normalized):
        predicate, inverse, kind = "jeClenomTimu", False, "team"
    else:
        return None

    facts = []
    seen = set()
    for number, hit in enumerate(hits, 1):
        chunk = hit["chunk"]
        if chunk.get("source_type") != "ontology" or chunk.get("entity_type") != "NamedIndividual":
            continue
        for line in chunk["text"].splitlines():
            parts = [part.strip() for part in line.strip().rstrip(".").split(" - ", 2)]
            if len(parts) != 3 or parts[1] != predicate:
                continue
            subject, _, value = parts
            target = value if inverse else subject
            if not _mentioned(target, normalized) or (subject, predicate, value) in seen:
                continue
            if kind == "age" and not value.isdecimal():
                continue
            seen.add((subject, predicate, value))
            facts.append((subject, value, f"S{number}"))
    if not facts:
        return None

    sentences, values = [], []
    for subject, value, source in facts:
        if kind == "team":
            sentence = f"Podľa školskej ontológie je {subject} členom tímu {value}. [{source}]"
        elif kind == "venue":
            sentence = f"Podľa školskej ontológie sa {subject} koná na športovisku {value}. [{source}]"
        elif kind == "age":
            sentence = f"V školskej ontológii má {subject} uvedený vek {value} rokov. [{source}]"
        else:
            sentence = f"Podľa školskej ontológie tím {value} trénuje {subject}. [{source}]"
        sentences.append(sentence)
        values.append(subject if inverse else value)
    sentences.append("Ide o fiktívny školský príklad.")
    return {"answer": " ".join(sentences), "sources": list(dict.fromkeys(source for _, _, source in facts)),
            "insufficient_evidence": False, "answer_method": "ontology_facts", "evidence_values": values}
