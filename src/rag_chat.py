"""
This is the core of the RAG system: it takes the user's question, searches the vector database,
builds the context, maintains recent conversation memory, and uses a cache
so repeated questions do not cost extra time or money.
"""
import hashlib
import json
import re
import time
from pathlib import Path

from groq import Groq, RateLimitError

import config
from vector_store import get_or_create_collection, search


class ResponseCache:
    """A simple disk cache based on the question hash and conversation history."""

    def __init__(self, cache_dir: str = config.CACHE_DIR, ttl: int = config.CACHE_TTL_SECONDS):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl = ttl

    def _key(self, query: str, history_snapshot: str) -> str:
        raw = f"{query}::{history_snapshot}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, query: str, history_snapshot: str):
        key = self._key(query, history_snapshot)
        file_path = self.cache_dir / f"{key}.json"

        if not file_path.exists():
            return None

        data = json.loads(file_path.read_text(encoding="utf-8"))
        if time.time() - data["timestamp"] > self.ttl:
            file_path.unlink(missing_ok=True)
            return None

        return data["answer"]

    def set(self, query: str, history_snapshot: str, answer: str):
        key = self._key(query, history_snapshot)
        file_path = self.cache_dir / f"{key}.json"
        file_path.write_text(
            json.dumps({"answer": answer, "timestamp": time.time()}, ensure_ascii=False),
            encoding="utf-8",
        )


class ConversationMemory:
    """Keeps only the last N messages so the context does not grow too large."""

    def __init__(self, max_turns: int = config.MAX_MEMORY_TURNS):
        self.max_turns = max_turns
        self.history: list[dict] = []  # [{"role": "user"/"assistant", "content": str}]

    def add(self, role: str, content: str):
        self.history.append({"role": role, "content": content})
        max_messages = self.max_turns * 2
        if len(self.history) > max_messages:
            self.history = self.history[-max_messages:]

    def as_messages(self) -> list[dict]:
        return self.history

    def snapshot(self) -> str:
        """A shortened text version of the history used as part of the cache key."""
        return json.dumps(self.history[-4:], ensure_ascii=False)

    def clear(self):
        self.history = []


class RAGChat:
    def __init__(self):
        if not config.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY must be set in the .env file")

        self.client = Groq(api_key=config.GROQ_API_KEY)
        self.collection = get_or_create_collection()
        self.memory = ConversationMemory()
        self.cache = ResponseCache()

    def _build_context(self, hits: list[dict]) -> str:
        parts = []
        for h in hits:
            meta = h["metadata"]
            parts.append(
                f"[Resource: {meta['document_name']} - page {meta['page_number']}]\n{h['text']}"
            )
        return "\n\n---\n\n".join(parts)

    @staticmethod
    def _response_language(query: str) -> str:
        if any("\u0600" <= character <= "\u06ff" for character in query):
            return "Arabic"
        if any("\u4e00" <= character <= "\u9fff" for character in query):
            return "Chinese"
        if any("\u3040" <= character <= "\u30ff" for character in query):
            return "Japanese"
        if any("\uac00" <= character <= "\ud7af" for character in query):
            return "Korean"
        if any("\u0400" <= character <= "\u04ff" for character in query):
            return "Russian"
        return "the same language as the user's question"

    @staticmethod
    def _limit_sentences(text: str, limit: int = 5) -> str:
        sentences = [part.strip() for part in re.split(r"(?<=[.!?؟。！])\s+|\n+", text) if part.strip()]
        return " ".join(sentences[:limit])

    @staticmethod
    def _normalize_arabic(text: str) -> str:
        text = re.sub(r"[\u064b-\u065f\u0670]", "", text)
        text = re.sub(r"[إأآا]", "ا", text)
        text = text.replace("ى", "ي").replace("ة", "ه")
        return text

    @staticmethod
    def _rank_hits(query: str, hits: list[dict]) -> list[dict]:
        normalized_query = RAGChat._normalize_arabic(query).lower()
        query_terms = {
            term for term in re.findall(r"[\w\u0600-\u06ff]+", normalized_query) if len(term) > 2
        }
        ranked = []
        for hit in hits:
            normalized_text = RAGChat._normalize_arabic(hit["text"]).lower()
            text_terms = set(re.findall(r"[\w\u0600-\u06ff]+", normalized_text))
            lexical_score = len(query_terms & text_terms)
            semantic_score = max(0.0, 1.0 - float(hit.get("distance", 1.0)))
            ranked.append((lexical_score * 2 + semantic_score, hit))
        ranked.sort(key=lambda item: item[0], reverse=True)
        return [hit for _, hit in ranked]

    @staticmethod
    def _relevant_sentences(query: str, hits: list[dict], limit: int = 3) -> str:
        normalized_query = RAGChat._normalize_arabic(query).lower()
        query_terms = {
            term
            for term in re.findall(r"[\w\u0600-\u06ff]+", normalized_query)
            if len(term) > 2
        }
        candidates = []
        for hit_index, hit in enumerate(hits):
            for sentence_index, sentence in enumerate(
                re.split(r"(?<=[.!?؟。！])\s+|\n+", hit["text"])
            ):
                sentence = sentence.strip()
                if len(sentence.split()) < 5:
                    continue
                sentence_terms = set(
                    re.findall(r"[\w\u0600-\u06ff]+", RAGChat._normalize_arabic(sentence).lower())
                )
                score = len(query_terms & sentence_terms)
                if score:
                    candidates.append((score, -hit_index, -sentence_index, sentence))
        candidates.sort(reverse=True)
        selected = []
        for _, _, _, sentence in candidates:
            if sentence not in selected:
                selected.append(sentence)
            if len(selected) == limit:
                break
        return " ".join(selected)

    @staticmethod
    def _semantic_fallback(language: str, hits: list[dict], limit: int = 2) -> str:
        for hit in hits:
            text = hit["text"]
            if language == "Arabic" and not re.search(r"[\u0600-\u06ff]", text):
                continue
            if language != "Arabic" and re.search(r"[\u0600-\u06ff]", text):
                continue
            if hit.get("distance", 1) > 0.9:
                continue
            sentences = [
                sentence.strip()
                for sentence in re.split(r"(?<=[.!?؟。！])\s+|\n+", text)
                if len(sentence.split()) >= 5
            ]
            if sentences:
                return " ".join(sentences[:limit])
        return ""

    @staticmethod
    def _source_line(hits: list[dict], language: str = "English") -> str:
        sources = []
        for hit in hits:
            metadata = hit["metadata"]
            source = f"{metadata['document_name']} (page {metadata['page_number']})"
            if source not in sources:
                sources.append(source)
        labels = {
            "Arabic": ("المصادر", "لا يوجد مصدر مطابق."),
            "Chinese": ("来源", "没有找到匹配的文档来源。"),
            "Japanese": ("出典", "一致する文書ソースが見つかりません。"),
            "Korean": ("출처", "일치하는 문서 출처가 없습니다."),
            "Russian": ("Источники", "Подходящий источник документа не найден."),
        }
        label, empty = labels.get(language, ("Sources", "No matching document source found."))
        return f"{label}: " + "; ".join(sources[:3]) if sources else f"{label}: {empty}"

    @staticmethod
    def _fallback_answer(language: str, query: str, hits: list[dict], quota_reached: bool) -> str:
        relevant_text = RAGChat._relevant_sentences(query, hits)
        if not relevant_text:
            relevant_text = RAGChat._semantic_fallback(language, hits)
        if not relevant_text:
            not_found = {
                "Arabic": "لا توجد معلومات كافية للإجابة عن هذا السؤال في المستندات.",
                "Chinese": "文档中没有足够的信息来回答这个问题。",
                "Japanese": "この質問に答えるための十分な情報が文書にありません。",
                "Korean": "문서에 이 질문에 답할 충분한 정보가 없습니다.",
                "Russian": "В документах недостаточно информации, чтобы ответить на этот вопрос.",
            }.get(language, "The documents do not contain enough information to answer this question.")
            relevant_text = not_found
            return f"{relevant_text}\n{RAGChat._source_line([], language)}"
        return f"{relevant_text}\n{RAGChat._source_line(hits, language)}"

    def ask(self, query: str, top_k: int = config.TOP_K) -> str:
        history_snapshot = self.memory.snapshot()

        # 1) Retrieve the closest chunks from the vector database
        hits = self._rank_hits(query, search(query, top_k=max(top_k, 8), collection=self.collection))
        hits = hits[:top_k]
        context = self._build_context(hits) if hits else "there is no available context from the documents."

        # 2) تعليمات صارمة للموديل عشان يجاوب بشكل طبيعي ويحط المصدر في الآخر بس
        response_language = self._response_language(query)
        if response_language == "Arabic":
            smart_instructions = (
                "أجب باللغة العربية الفصحى السهلة والواضحة. أجب عن سؤال المستخدم مباشرة وباختصار، "
                "واستخدم معلومات السياق المستخرج فقط. اشرح المصطلح الطبي بكلمات بسيطة، "
                "واكتب بحد أقصى خمس جمل كاملة، ولا تضف مقدمة طويلة أو معلومات غير مطلوبة. "
                "لا تخلط الإنجليزية بالعربية إلا عند الحاجة، ولا تذكر مصادر داخل الإجابة؛ "
                "سيضيف التطبيق اسم الملف ورقم الصفحة تلقائيًا. إذا لم توجد إجابة كافية في السياق، "
                "قل ذلك بوضوح ولا تخترع معلومات."
            )
        else:
            smart_instructions = (
                f"Answer in {response_language}. Answer only the user's question using the retrieved context. "
                "Be specific and concise: use no more than five complete sentences. "
                "Do not add a long introduction, unrelated details, or information not supported by the context. "
                "Do not write a source list; the application will add the exact retrieved document sources separately. "
                "If the context does not answer the question, say so briefly and do not invent information."
            )

        context_label, question_label = (
            ("السياق المستخرج", "سؤال المستخدم")
            if response_language == "Arabic"
            else ("Retrieved context", "User question")
        )

        # 3) Build messages: system prompt, memory, and the current question with context
        messages = [{"role": "system", "content": config.SYSTEM_PROMPT}]
        messages.extend(self.memory.as_messages())
        messages.append({
            "role": "user",
            "content": f"{context_label}:\n{context}\n\n{smart_instructions}\n\n{question_label}: {query}",
        })
        
        # 4) Call the model through Groq
        try:
            response = self.client.chat.completions.create(
                model=config.LLM_MODEL,
                temperature=config.LLM_TEMPERATURE,
                max_tokens=config.LLM_MAX_TOKENS,
                messages=messages,
            )
            answer = f"{self._limit_sentences(response.choices[0].message.content.strip())}\n{self._source_line(hits, response_language)}"
        except RateLimitError:
            answer = self._fallback_answer(response_language, query, hits, quota_reached=True)
        except Exception as error:
            print(f"\n⚠️ The language model request failed: {error}")
            answer = self._fallback_answer(response_language, query, hits, quota_reached=False)

        # 5) Update memory and cache
        self.memory.add("user", query)
        self.memory.add("assistant", answer)
        self.cache.set(query, history_snapshot, answer)

        return answer

    def chat_loop(self):
        print("💬 Type your question (or 'exit' to quit, 'clear' to reset memory)\n")
        while True:
            query = input("You: ").strip()
            if not query:
                continue
            if query.lower() in ("exit", "quit"):
                print("👋 Goodbye ")
                break
            if query.lower() == "clear":
                self.memory.clear()
                print("🧹 Memory cleared")
                continue

            answer = self.ask(query)
            print(f"\n🤖 Assistant : {answer}\n")


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    rag = RAGChat()
    rag.chat_loop()