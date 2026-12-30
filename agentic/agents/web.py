"""Web agent: searches the internet and keeps the useful pages."""
from agentic.agents.selection import select_relevant
from agentic.guardrails import looks_like_injection
from agentic.state import AgentInput
from agentic.tools.web import search_web


def web_agent(state: AgentInput) -> dict:
    query = state["task"]["query"]
    event = {"step": "web", "query": query}

    found = search_web.invoke({"query": query})
    if found["error"]:
        return {"trace": [event | {"error": found["error"]}]}

    pages = [p for p in found["results"] if not looks_like_injection(p["title"] + " " + p["text"])]
    texts = [f"{p['title']}\n{p['text']}" for p in pages]
    positions, comment, usage = select_relevant("web", query, texts)
    evidence = [
        {"agent": "web", "source": pages[i]["title"], "url": pages[i]["url"], "text": pages[i]["text"]}
        for i in positions
    ]
    event |= {
        "found": len(pages), "kept": len(evidence), "comment": comment,
        "blocked": len(found["results"]) - len(pages), "urls": [p["url"] for p in pages],
    }
    return {"evidence": evidence, "usage": usage, "trace": [event]}
