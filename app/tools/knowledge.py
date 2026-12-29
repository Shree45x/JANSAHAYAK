"""Reads scheme files from the okf/schemes folder.

The bot uses this file to get checked facts about a scheme.
"""
from pathlib import Path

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



def search_okf(query: str) -> str:
    """Return scheme information for a question. FAKE for now: we build the real one next."""
    return f"[fake knowledge result for: {query}]"