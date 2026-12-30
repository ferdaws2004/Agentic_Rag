"""The configurations to compare. They all use the same LLM, the same index and the same Top-K."""
import time
import uuid

from agentic import settings
from agentic.assistant import Assistant
from agentic.llm import _usage, get_llm
from agentic.single_agent import SingleAgent
from src import rag_pipeline  # original RAG, unchanged

CONFIGURATIONS = {
    "classical": ("Classical RAG", ["documents"]),
    "agentic_docs": ("Agentic: documents", ["documents"]),
    "agentic_docs_sql": ("Agentic: documents + SQL", ["documents", "sql"]),
    "agentic_docs_web": ("Agentic: documents + web", ["documents", "web"]),
    "agentic_all": ("Agentic: 3 sources", ["documents", "sql", "web"]),
    "single_agent": ("Single-Agent: 3 sources", ["documents", "sql", "web"]),  # bonus
}


def ask_classical(question: str) -> dict:
    """Run the original pipeline. Only its LLM call is redirected, to use the same model and count tokens."""
    usage = []

    def measured_call(messages: list[dict]) -> str:
        start = time.perf_counter()
        message = get_llm().invoke(messages)
        usage.append(_usage("generation", message, start))
        return message.text.strip()

    rag_pipeline.call_llm = measured_call
    start = time.perf_counter()
    result = rag_pipeline.generate_answer(question, top_k=settings.DOC_TOP_K)
    return {
        "answer": result.answer,
        "sources": [f"{c.source}, page {c.page}: {c.text}" for c in result.retrieved],
        "usage": usage, "seconds": round(time.perf_counter() - start, 2), "rounds": 1,
    }


def ask_agentic(assistant: Assistant | SingleAgent, question: str, agents: list[str]) -> dict:
    result = assistant.ask(question, f"evaluation-{uuid.uuid4()}", agents)  # no memory between questions
    if result["status"] == "error":
        raise RuntimeError(result["error"])
    failed = [e["error"] for e in result["trace"] if "Agent failed" in str(e.get("error"))]
    if failed:  # an agent stopped by the quota would make the comparison unfair
        raise RuntimeError(failed[0])
    return {
        "answer": result["answer"],
        "sources": [f"{s['source']} {s['url'] or ''}: {s['text']}" for s in result["sources"]],
        "usage": result["usage"], "seconds": result["seconds"], "rounds": result["round"],
    }
