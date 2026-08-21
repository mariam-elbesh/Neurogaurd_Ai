"""
This code builds the vector database using Chroma
and searches it during questions.
"""
import chromadb
from chromadb.utils import embedding_functions

import config
from chunker import build_chunks


def get_embedding_function():
    return embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=config.EMBEDDING_MODEL
    )


def get_chroma_client():
    return chromadb.PersistentClient(path=config.CHROMA_PERSIST_DIR)


def get_or_create_collection(client=None):
    if client is None:
        client = get_chroma_client()

    collection = client.get_or_create_collection(
        name=config.COLLECTION_NAME,
        embedding_function=get_embedding_function(),
        metadata={"hnsw:space": "cosine"},
    )
    return collection


def build_vector_db(chunks: list[dict] | None = None) -> "chromadb.Collection":
    """
    Builds the vector database from scratch, or adds to it if it already exists.
    """
    if chunks is None:
        chunks = build_chunks()

    if not chunks:
        print("⚠️  There are no chunks to build the vector database from")
        return get_or_create_collection()

    collection = get_or_create_collection()

    ids = [str(c["chunk_id"]) for c in chunks]
    documents = [c["text"] for c in chunks]
    metadatas = [
        {
            "document_name": c["document_name"],
            "page_number": c["page_number"],
            "source": c["source"],
        }
        for c in chunks
    ]

    # Add batches for better performance
    batch_size = 100
    for i in range(0, len(ids), batch_size):
        collection.upsert(
            ids=ids[i:i + batch_size],
            documents=documents[i:i + batch_size],
            metadatas=metadatas[i:i + batch_size],
        )
        print(f"✅ Added batch {i // batch_size + 1} ({len(ids[i:i + batch_size])} chunks)")

    print(f"\n🎉 Vector DB ready - total items: {collection.count()}")
    return collection


def search(query: str, top_k: int = config.TOP_K, collection=None) -> list[dict]:
    """
    Returns the closest top_k chunks for the question, each with text, metadata, and distance.
    """
    if collection is None:
        collection = get_or_create_collection()

    results = collection.query(
        query_texts=[query],
        n_results=top_k,
    )

    hits = []
    for i in range(len(results["documents"][0])):
        hits.append({
            "text": results["documents"][0][i],
            "metadata": results["metadatas"][0][i],
            "distance": results["distances"][0][i],
        })
    return hits


if __name__ == "__main__":
    build_vector_db()