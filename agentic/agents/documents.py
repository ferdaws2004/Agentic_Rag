"""Document agent: searches the PDF guides and keeps the useful passages."""
from agentic.agents.selection import select_relevant
from agentic.guardrails import looks_like_injection
from agentic.state import AgentInput
from agentic.tools.documents import search_documents


def documents_agent(state: AgentInput) -> dict:
    query = state["task"]["query"]
    event = {"step": "documents", "query": query}

    found = search_documents.invoke({"query": query})
    if found["error"]:
        return {"trace": [event | {"error": found["error"]}]}

    passages = [p for p in found["passages"] if not looks_like_injection(p["text"])]
    positions, comment, usage = select_relevant("documents", query, [p["text"] for p in passages])
    evidence = [
        {
            "agent": "documents",
            "source": f"{passages[i]['source']}, page {passages[i]['page']}",
            "url": None,
            "text": passages[i]["text"],
        }
        for i in positions
    ]
    event |= {"found": len(passages), "kept": len(evidence), "comment": comment}
    return {"evidence": evidence, "usage": usage, "trace": [event]}
