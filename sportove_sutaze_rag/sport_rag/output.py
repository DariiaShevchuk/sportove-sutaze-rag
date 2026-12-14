"""Oddelenie konečnej odpovede od inline blokov <think> v texte modelu."""

import json
import re


_TAG = re.compile(r"<\s*(/?)\s*think\s*>", re.IGNORECASE)


def final_answer_text(text):
    """Odstráni aj prefix pred osamelým </think> a nedokončený blok.

    Niektoré modely nevypíšu úvodný <think>, iba koncový marker. Text pred
    takým markerom sa preto nesmie považovať za konečnú odpoveď.
    """
    result, depth, start = [], 0, 0
    for tag in _TAG.finditer(text):
        if not tag.group(1):
            if depth == 0:
                result.append(text[start:tag.start()])
            depth += 1
        elif depth:
            depth -= 1
            if depth == 0:
                start = tag.end()
        else:
            result = []
            start = tag.end()
    if depth == 0:
        result.append(text[start:])
    return "".join(result).strip()


def clean_model_response(text):
    """Čistí text aj answer vo validnom JSON bez poškodenia jeho obalu."""
    text = text.strip()
    candidate = re.sub(r"^```(?:json|text)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
    try:
        value = json.loads(candidate)
    except ValueError:
        value = None
    if isinstance(value, dict) and isinstance(value.get("answer"), str):
        answer = final_answer_text(value["answer"])
        if answer != value["answer"]:
            value["answer"] = answer
            return json.dumps(value, ensure_ascii=False)
        return text
    cleaned = final_answer_text(text)
    # Po inline bloku môže nasledovať JSON odpoveď s vlastným answer poľom.
    if cleaned != text and cleaned:
        return clean_model_response(cleaned)
    return cleaned
