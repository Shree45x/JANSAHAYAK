"""Reads scheme files from the okf/schemes folder.

The bot uses this file to get checked facts about a scheme.
"""
import re
from pathlib import Path

import yaml

# This file is app/tools/knowledge.py, so parents[2] is the main project folder
SCHEMES_FOLDER = Path(__file__).resolve().parents[2] / "okf" / "schemes"


def list_concepts() -> list[str]:
    """Return the id of every scheme file, for example ["pm-kisan"]."""
    return sorted(file.stem for file in SCHEMES_FOLDER.glob("*.md"))


def read_concept(concept_id: str) -> str:
    """Return the full text of one scheme file, or a clear "not found" message."""
    # Our older code says pm_kisan and the file is pm-kisan, so accept both
    clean_id = concept_id.strip().lower().replace("_", "-")

    # Only open files we know about, so nobody can ask for ../../.env
    if clean_id not in list_concepts():
        return f"Scheme not found: {concept_id}"

    # utf-8 keeps Hindi and Marathi text correct on Windows
    return (SCHEMES_FOLDER / f"{clean_id}.md").read_text(encoding="utf-8")



def load_scheme(concept_id: str | None) -> dict | None:
    """Split one scheme file into its data and its text. None if there is no such file."""
    # The eligibility agent saves pm_kisan, but the file is pm-kisan
    concept_id = (concept_id or "").replace("_", "-")
    if concept_id not in list_concepts():
        return None
    # The file is: --- YAML data --- text for people
    _, data, text = read_concept(concept_id).split("---", 2)
    return {**yaml.safe_load(data), "text": text.strip()}


def simplify(text: str) -> str:
    """Lowercase the text and turn every symbol into a space: "PM-Kisan?" -> " pm kisan "."""
    # \u0900-\u097f are the Hindi and Marathi letters
    return " " + re.sub(r"[^a-z0-9\u0900-\u097f]+", " ", text.lower()) + " "


def search_okf(query: str) -> list[str]:
    """Return the ids of the schemes named in the query, or an empty list. Never guess."""
    query = simplify(query)
    return [
        concept_id
        for concept_id in list_concepts()
        # rstrip keeps the space in front, so "apy" does not match "therapy"
        if any(simplify(name).rstrip() in query for name in load_scheme(concept_id)["names"])
    ]