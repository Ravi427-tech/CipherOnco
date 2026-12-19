import os
import json
import hashlib
import re
from typing import List, Dict, Any

class ResilientCosineVectorStore:
    """
    High-Performance Zero-Dependency Clinical Vector Store.
    Uses deterministic lexical overlap over explicitly verified source documents.
    """
    def __init__(self, storage_path: str):
        self.storage_path = os.path.join(storage_path, "knowledge_store.json")
        self.documents: Dict[str, Dict[str, Any]] = {}
        self._load()

    def _load(self):
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, "r", encoding="utf-8") as f:
                    stored = json.load(f)
                self.documents = {
                    doc_id: document for doc_id, document in stored.items()
                    if document.get("metadata", {}).get("verified") is True
                    and str(document.get("metadata", {}).get("source_url", "")).startswith("https://")
                }
                if len(self.documents) != len(stored):
                    self._save()
            except (OSError, json.JSONDecodeError) as error:
                raise RuntimeError("The local knowledge index could not be read.") from error

    def _save(self):
        with open(self.storage_path, "w", encoding="utf-8") as f:
            json.dump(self.documents, f, indent=2)

    def _tokenize(self, text: str) -> set[str]:
        return {word for word in re.findall(r"[a-z0-9]+", text.lower()) if len(word) > 2}

    def upsert(self, documents: List[str], metadatas: List[Dict[str, Any]], ids: List[str]):
        for doc_id, text, meta in zip(ids, documents, metadatas):
            if meta.get("verified") is not True or not str(meta.get("source_url", "")).startswith("https://"):
                raise ValueError("Knowledge documents must have an operator-verified HTTPS source.")
            self.documents[doc_id] = {
                "text": text,
                "metadata": meta,
            }
        self._save()

    def query(self, query_texts: List[str], n_results: int = 3) -> Dict[str, List[List[str]]]:
        if not self.documents:
            return {"documents": [[]]}
        results = []
        for query in query_texts:
            query_tokens = self._tokenize(query)
            ranked = []
            for document in self.documents.values():
                document_tokens = self._tokenize(document["text"])
                overlap = len(query_tokens & document_tokens)
                if overlap:
                    metadata = document["metadata"]
                    source = f"{metadata['source_name']} — {metadata['source_url']}"
                    ranked.append((overlap / max(len(query_tokens), 1), f"{document['text']}\nSource: {source}"))
            ranked.sort(key=lambda item: item[0], reverse=True)
            results.append([text for score, text in ranked[:n_results] if score > 0])
        return {"documents": results}


class ChromaVectorStoreService:
    """
    Dual-Mode Vector Store:
    Attempts ChromaDB initialization first. If ChromaDB or hnswlib is not available,
    seamlessly falls back to ResilientCosineVectorStore.
    """
    def __init__(self, db_path: str = None):
        if not db_path:
            db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../chroma_db"))
        
        os.makedirs(db_path, exist_ok=True)
        self.db_path = db_path
        self.use_chroma = False
        self.collection = None
        self.fallback_store = ResilientCosineVectorStore(db_path)

        # Use ResilientCosineVectorStore by default for instantaneous zero-network startup
        self.use_chroma = False
        self.collection = self.fallback_store

        self._remove_unverified_documents()

    def _remove_unverified_documents(self):
        documents = self.fallback_store.documents
        verified = {
            doc_id: document for doc_id, document in documents.items()
            if document.get("metadata", {}).get("verified") is True
            and str(document.get("metadata", {}).get("source_url", "")).startswith("https://")
        }
        if len(verified) != len(documents):
            self.fallback_store.documents = verified
            self.fallback_store._save()

    def add_verified_source(self, document_id: str, text: str, source_name: str, source_url: str):
        self.fallback_store.upsert(
            documents=[text],
            metadatas=[{
                "verified": True,
                "source_name": source_name,
                "source_url": source_url,
            }],
            ids=[document_id],
        )

    def search_clinical_knowledge(self, query: str, top_k: int = 3) -> List[str]:
        results = self.fallback_store.query(query_texts=[query], n_results=top_k)
        return results.get("documents", [[]])[0]

vector_store_service = ChromaVectorStoreService()
