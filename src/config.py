"""
All project settings are here so they can be controlled from one place.
"""
import os
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _project_path(value: str) -> str:
    """Resolve relative project paths from the repository root."""
    return value if os.path.isabs(value) else os.path.join(BASE_DIR, value)

# ------------------------------------------------------------------
# Paths
# ------------------------------------------------------------------
DATA_FOLDER = _project_path(os.getenv("DATA_FOLDER", "data"))
CHROMA_PERSIST_DIR = _project_path(os.getenv("CHROMA_PERSIST_DIR", "chroma_db"))
CACHE_DIR = _project_path(os.getenv("CACHE_DIR", "cache"))
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "rag_documents")
# ------------------------------------------------------------------
# Chunking
# ------------------------------------------------------------------
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", 500))       # Number of words in each chunk
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", 50))  # Overlap between chunks
MIN_CHUNK_WORDS = int(os.getenv("MIN_CHUNK_WORDS", 30))

# ------------------------------------------------------------------
# Embeddings (a local multilingual model with good Arabic support)
# ------------------------------------------------------------------
EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL", "paraphrase-multilingual-MiniLM-L12-v2"
)

# ------------------------------------------------------------------
# LLM (Groq)
# ------------------------------------------------------------------
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
LLM_MODEL = os.getenv("LLM_MODEL")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", 0.7))
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", 300))

# ------------------------------------------------------------------
# Retrieval
# ------------------------------------------------------------------
TOP_K = int(os.getenv("TOP_K", 8))

# ------------------------------------------------------------------
# Memory and cache
# ------------------------------------------------------------------
MAX_MEMORY_TURNS = int(os.getenv("MAX_MEMORY_TURNS", 6))  # Number of question/answer pairs to retain
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", 60 * 60 * 24))  # One full day

SYSTEM_PROMPT = """You are an intelligent assistant specialized in answering questions based on specific documents (RAG).

Rely solely on the Context retrieved from the documents and the previous conversation context.

If the information is not present in the context, state clearly that you cannot find a sufficient answer in the documents, and do not invent information.

Answer in exactly the same language as the user's question, including greetings and short questions.

When the question is Arabic, use clear, natural Modern Standard Arabic with simple medical vocabulary.
Explain difficult medical terms briefly in Arabic and do not mix languages unnecessarily.

Answer directly and specifically in no more than five complete sentences. Do not add unrelated details.

Be accurate, organized, and professional in your style.

If appropriate, mention the document name and page number from which you obtained the information."""

