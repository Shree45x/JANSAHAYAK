"""Loads the official PDFs into Pinecone. Run it once, and again when a PDF changes."""
import re
from pathlib import Path

from pypdf import PdfReader

from app.tools.guidelines import INDEX_NAME, NAMESPACE, get_index, get_pinecone

# The file name is the scheme id: data/guidelines/pm-kisan.pdf
PDF_FOLDER = Path(__file__).resolve().parents[1] / "data" / "guidelines"

# A line that starts a new section, such as "5.2 The cut-off date" or "6. Strategy"
SECTION_START = re.compile(r"\d{1,2}(\.\d{1,2})*\.?\s+\S")

HEADING_WORDS = 15  # a section this short is only a heading, so the next one joins it
CHUNK_WORDS = 180   # small enough for the model, which reads only 507 tokens
OVERLAP_WORDS = 40  # repeated when we must cut a long section


def read_sections(pdf_path: Path) -> list[list[tuple[str, int]]]:
    """Split the PDF at its section numbers. A section is a list of (word, page) pairs."""
    sections = [[]]
    for page_number, page in enumerate(PdfReader(pdf_path).pages, start=1):
        for line in page.extract_text().splitlines():
            line = line.strip()
            if line.isdigit():
                continue  # only the page number at the top of the page
            if SECTION_START.match(line) and len(sections[-1]) > HEADING_WORDS:
                sections.append([])
            sections[-1] += [(word, page_number) for word in line.split()]
    return sections


def make_chunks(sections: list[list[tuple[str, int]]], scheme_id: str) -> list[dict]:
    """Make one chunk from each section. Cut a long section into overlapping chunks."""
    chunks = []
    for words in sections:
        for start in range(0, len(words), CHUNK_WORDS - OVERLAP_WORDS):
            piece = words[start : start + CHUNK_WORDS]
            chunks.append(
                {
                    "_id": f"{scheme_id}-{len(chunks)}",
                    "text": " ".join(word for word, _ in piece),
                    "page": piece[0][1],  # the page where this chunk starts
                    "scheme_id": scheme_id,
                }
            )
            if start + CHUNK_WORDS >= len(words):
                break  # this chunk already reached the end of the section
    return chunks


def create_index_if_missing() -> None:
    """Create the index the first time. Pinecone will make the embeddings for us."""
    indexes = get_pinecone().indexes
    if indexes.exists(INDEX_NAME):
        return
    print("Creating the index. This can take a minute...")
    text_field = {"type": "string", "embed": {"model": "multilingual-e5-large"}}
    indexes.create(name=INDEX_NAME, schema={"fields": {"text": text_field}})


def delete_old_chunks(scheme_id: str, chunk_count: int) -> None:
    """Remove chunks left from an earlier, longer version. Ids that don't exist are ignored."""
    old_ids = [f"{scheme_id}-{number}" for number in range(chunk_count, chunk_count + 500)]
    get_index().documents.delete(namespace=NAMESPACE, ids=old_ids)


def main() -> None:
    """Load every PDF in the folder."""
    create_index_if_missing()
    for pdf_path in sorted(PDF_FOLDER.glob("*.pdf")):
        scheme_id = pdf_path.stem
        chunks = make_chunks(read_sections(pdf_path), scheme_id)
        # The same id overwrites the old chunk
        result = get_index().documents.batch_upsert(namespace=NAMESPACE, documents=chunks)
        for error in result.errors:
            print("  ", error)
        delete_old_chunks(scheme_id, len(chunks))
        print(f"{pdf_path.name}: {len(chunks)} chunks, {len(result.failed_items)} failed")


if __name__ == "__main__":
    main()