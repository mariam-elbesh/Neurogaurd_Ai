"""
One script that runs all steps in order:
1) Read the PDFs
2) Split them into chunks
3) Build the vector database
4) Open the chat
"""
from pdf_loader import load_pdfs
from chunker import build_chunks
from vector_store import build_vector_db
from rag_chat import RAGChat

def setup_pipeline():
    print("🚀 Step 1: Read the PDFs")
    pages = load_pdfs()

    print("\n🚀 Step 2: Split the text into chunks")
    chunks = build_chunks(pages)

    print("\n🚀 Step 3: Build the vector database")
    build_vector_db(chunks)

    print("\n✅ The pipeline is ready")


if __name__ == "__main__":
    setup_pipeline()

    print("\n🚀 Step 4: Start the chat")
    rag = RAGChat()
    rag.chat_loop()