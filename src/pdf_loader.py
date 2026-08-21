"""
This code reads all PDF files from a folder and extracts text from every page.
"""
import os
import pymupdf as fitz  # PyMuPDF

import config


def load_pdfs(data_path: str = config.DATA_FOLDER) -> list[dict]:
    """
    For each page, returns a list containing {file, page, text}.
    """
    if not os.path.isdir(data_path):
        raise FileNotFoundError(f"The folder does not exist: {data_path}")
    
    pdf_files = [f for f in os.listdir(data_path) if f.lower().endswith(".pdf")]
    print(f"📄 Found {len(pdf_files)} PDF file(s) in '{data_path}'")
    print("=" * 50)

    all_pages = []

    for file_name in pdf_files:
        file_path = os.path.join(data_path, file_name)
        print(f"\n📘 Processing file: {file_name}")

        try:
            doc = fitz.open(file_path)
        except Exception as e:
            print(f"⚠️  Failed to open file {file_name}: {e}")
            continue

        print(f"Number of pages: {len(doc)}")
        print("-" * 50)

        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text()

            if not text.strip():
                continue

            print(f"Page {page_num + 1}: {len(text)} characters")

            all_pages.append({
                "file": file_name,
                "page": page_num + 1,
                "text": text,
            })

        doc.close()

    print("\n✅ Done loading all PDFs")
    print(f"🔥 Total pages with text: {len(all_pages)}")
    return all_pages


if __name__ == "__main__":
    pages = load_pdfs()
    for p in pages[:2]:
        print(f"\n[{p['file']} - page {p['page']}]")
        print(p["text"][:300])