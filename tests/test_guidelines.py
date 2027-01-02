"""Checks the RAG part without calling Pinecone."""
from types import SimpleNamespace

import app.tools.guidelines as guidelines
from pipelines.load_guidelines import (
    CHUNK_WORDS,
    OVERLAP_WORDS,
    PDF_FOLDER,
    make_chunks,
    read_sections,
)


def test_long_section_is_cut_with_overlap():
    """Every word must be in a chunk, and neighbours must share some words."""
    long_section = [(f"word{number}", 1 + number // 300) for number in range(1000)]
    chunks = make_chunks([long_section], "test")
    texts = [chunk["text"].split() for chunk in chunks]

    assert max(len(text) for text in texts) == CHUNK_WORDS
    assert texts[0][-OVERLAP_WORDS:] == texts[1][:OVERLAP_WORDS]
    assert {word for text in texts for word in text} == {word for word, _ in long_section}
    assert len({chunk["_id"] for chunk in chunks}) == len(chunks)


def test_pm_kisan_pdf_is_split_at_its_sections():
    """The rule about false information must be alone in its chunk, on page 3."""
    chunks = make_chunks(read_sections(PDF_FOLDER / "pm-kisan.pdf"), "pm-kisan")
    matches = [chunk for chunk in chunks if "liable for recovery" in chunk["text"]]
    assert len(matches) == 1
    assert matches[0]["text"].startswith("4.2 For the purpose of exclusion")
    assert matches[0]["page"] == 3


def test_search_uses_only_the_right_scheme(monkeypatch):
    """The filter must be sent, and the page must come back as a whole number."""
    sent = {}

    def fake_search(**arguments):
        sent.update(arguments)
        return SimpleNamespace(matches=[SimpleNamespace(text="Sale Deed", page=4.0, score=0.8)])

    fake_index = SimpleNamespace(documents=SimpleNamespace(search=fake_search))
    monkeypatch.setattr(guidelines, "get_index", lambda: fake_index)

    result = guidelines.search_guidelines("I bought land", "pm-kisan")
    assert sent["filter"] == {"scheme_id": {"$eq": "pm-kisan"}}
    assert result == [{"text": "Sale Deed", "page": 4, "score": 0.8}]