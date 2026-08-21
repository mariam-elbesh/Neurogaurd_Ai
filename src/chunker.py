"""
This code takes text pages from pdf_loader and splits them into chunks ready for the vector database.
"""
import re

import config
from pdf_loader import load_pdfs


def clean_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^\w\s.,;:?!()\-\u0600-\u06FF]", "", text)  # preserves Arabic text
    return text.strip()


def chunk_text_smart(text: str, chunk_size: int, overlap: int) -> list[str]:
    words = text.split()
    chunks = []
    start = 0

    while start < len(words):
        end = start + chunk_size
        chunk = " ".join(words[start:end])
        chunks.append(chunk)

        if end >= len(words):
            break
        start += chunk_size - overlap

    return chunks


def build_chunks(pages: list[dict] | None = None) -> list[dict]:
    if pages is None:
        pages = load_pdfs()

    all_chunks = []
    chunk_id = 0

    for page_data in pages:
        raw_text = page_data["text"]
        text = clean_text(raw_text)

        if not text:
            continue

        chunks = chunk_text_smart(text, config.CHUNK_SIZE, config.CHUNK_OVERLAP)

        for chunk in chunks:
            if len(chunk.split()) < config.MIN_CHUNK_WORDS:
                continue

            all_chunks.append({
                "chunk_id": chunk_id,
                "document_name": page_data["file"],
                "page_number": page_data["page"],
                "text": chunk,
                "chunk_length": len(chunk.split()),
                "source": f"{page_data['file']}_page_{page_data['page']}",
            })
            chunk_id += 1

    print(f"🔥 Total chunks created: {len(all_chunks)}")
    return all_chunks


if __name__ == "__main__":
    chunks = build_chunks()
    for c in chunks[:3]:
        print(f"\n📌 ID: {c['chunk_id']} | {c['source']}")
        print(c["text"][:200])