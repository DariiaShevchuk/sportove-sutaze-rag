"""Textový export explicitných údajov RDF/XML. Nevykonáva OWL reasoning."""

from pathlib import Path
import xml.etree.ElementTree as ET


NS = {"rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
      "rdfs": "http://www.w3.org/2000/01/rdf-schema#", "owl": "http://www.w3.org/2002/07/owl#"}
ABOUT = "{" + NS["rdf"] + "}about"
RESOURCE = "{" + NS["rdf"] + "}resource"


def name(uri):
    return uri.rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def read_ontology(source: Path):
    root = ET.parse(source).getroot()
    records, counts = [], {}
    kinds = {"Class": "Trieda", "ObjectProperty": "Objektová vlastnosť",
             "DatatypeProperty": "Dátová vlastnosť", "NamedIndividual": "Jedinec"}
    for kind, label in kinds.items():
        nodes = [node for node in root.findall("owl:" + kind, NS) if node.get(ABOUT)]
        counts[kind] = len(nodes)
        for node in nodes:
            uri = node.get(ABOUT)
            identifier = name(uri)
            comment = node.findtext("rdfs:comment", "", NS).strip()
            lines = ["Zdroj: školská ontológia Športové súťaže; zjednodušený model.",
                     label + ": " + identifier + " (" + identifier.replace("_", " ") + ")."]
            if comment:
                lines.append("Opis: " + comment)
            if kind == "Class":
                for parent in node.findall("rdfs:subClassOf", NS):
                    if parent.get(RESOURCE):
                        lines.append("Priama nadtrieda: " + name(parent.get(RESOURCE)) + ".")
            if kind in {"ObjectProperty", "DatatypeProperty"}:
                for tag, description in [("rdfs:domain", "Doména"), ("rdfs:range", "Rozsah"),
                                         ("owl:inverseOf", "Inverzná vlastnosť")]:
                    value = node.find(tag, NS)
                    if value is not None and value.get(RESOURCE):
                        lines.append(description + ": " + name(value.get(RESOURCE)) + ".")
            if kind == "NamedIndividual":
                lines.append("Údaj je súčasťou školského modelu; fiktívny príklad nie je výsledkom skutočnej súťaže.")
                for assertion in node:
                    namespace, predicate = assertion.tag.lstrip("{").split("}", 1)
                    value = assertion.get(RESOURCE)
                    if namespace == NS["rdf"] and predicate == "type" and value:
                        lines.append(identifier + " patrí do triedy " + name(value) + ".")
                    elif namespace not in NS.values():
                        value = name(value) if value else (assertion.text or "").strip()
                        if value:
                            lines.append(identifier + " - " + predicate + " - " + value + ".")
            if identifier.startswith(("SportovecDo", "SportovecOd")):
                lines.append("Modelová veková trieda nenahrádza oficiálne kategórie športového zväzu.")
            records.append({"id": "ONTO01:" + identifier, "record_id": "ONTO01:" + identifier,
                            "doc_id": "ONTO01", "title": "Ontológia: " + identifier,
                            "source_type": "ontology", "source_file": source.name,
                            "source_url": "", "sport": "Ontológia", "language": "sk", "pdf_page": None,
                            "entity_uri": uri, "entity_type": kind, "version": "školský model",
                            "text": "\n".join(lines)})
    return records, counts
