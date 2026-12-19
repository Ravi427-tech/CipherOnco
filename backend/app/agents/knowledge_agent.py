from typing import List, Dict, Any
from backend.app.services.vector_store import vector_store_service

class KnowledgeAgent:
    """
    Knowledge Agent: Responsible for querying ChromaDB RAG vector repository,
    retrieving similar clinical historical cases, and fetching evidence-based
    oncology clinical practice guidelines (NCCN, ASCO, ASTRO).
    """
    def __init__(self):
        self.name = "Oncology Clinical Knowledge & RAG Agent"

    def query_guidelines(self, clinical_query: str, top_k: int = 3) -> List[str]:
        return vector_store_service.search_clinical_knowledge(clinical_query, top_k=top_k)

    def find_comparable_cases(self, diagnosis: str, stage: str = "") -> List[Dict[str, str]]:
        return []

knowledge_agent = KnowledgeAgent()
