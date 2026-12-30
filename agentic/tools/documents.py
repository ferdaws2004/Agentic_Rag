"""Tool 1: search the PDF documents with the retriever of the original RAG."""
from langchain_core.tools import tool

from agentic import settings
from src.retrieval import retrieve_documents  # comes from classical_rag, unchanged


@tool
def search_documents(query: str) -> dict:
    """Search the Tunisia tourism PDF guides (history, sites, practical advice). Write the query in English."""
    try:
        chunks = retrieve_documents(query, settings.DOC_TOP_K)
    except Exception as exc:
        return {"passages": [], "error": f"Document search failed: {exc}"}

    passages = [
        {"source": c.source, "page": c.page, "score": c.score, "text": c.text}
        for c in chunks
    ]
    return {"passages": passages, "error": None}
