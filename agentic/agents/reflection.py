"""Reflection: checks the evidence and decides whether to search again."""
from pydantic import BaseModel, Field

from agentic.agents.orchestrator import AGENTS, Task
from agentic.guardrails import wrap_data
from agentic.llm import UNTRUSTED_RULE, ask_structured
from agentic.state import State

MAX_ROUNDS = 3


class Reflection(BaseModel):
    sufficient: bool = Field(description="True if the evidence answers every part of the question")
    missing: str = Field(description="What is still missing, empty if nothing")
    contradictions: str = Field(description="Facts on which the sources disagree, and which version is the most recent and reliable, with the reason. Empty if none")
    next_tasks: list[Task] = Field(
        description="If not sufficient: new searches that could find what is missing. Otherwise empty"
    )


SYSTEM = """You check the evidence collected by an assistant about tourism in Tunisia.
Decide whether it is enough to answer EVERY part of the question.

Available agents:
{agents}

Rules:
- Use only the evidence, not your own knowledge.
- Evidence that answers in other words, or for a narrower scope, is enough: do not ask for more precision than the question.
- A database result with 0 row only proves that the database does not contain the information.
- If something is missing, write new queries in English: other words, a more precise question, or another agent.
- The document agent compares meanings: its query must describe the subject only, for example "history of the Bardo Museum". Never write "the guide", "mentioned" or the year of the guide in it, because these words attract the wrong pages.
- Never repeat a query that was already done.
- If an agent failed, use another one.
- The guides and the database can be outdated or incomplete. If the question asks about the present situation, or if the sources disagree about something that changes with time, they are not enough: check with the web agent if it is available and was not used.
{rule}"""


def number_sources(evidence: list[dict]) -> list[dict]:
    """Remove duplicates found in several rounds. The position in the list is the citation number."""
    unique: dict[tuple, dict] = {}
    for item in evidence:
        # The same web page found twice counts as one source, even with a different extract
        key = (item["url"],) if item["url"] else (item["source"], item["text"])
        if key not in unique:
            unique[key] = dict(item)
        elif item["text"] not in unique[key]["text"]:
            unique[key]["text"] += "\n" + item["text"]
    return list(unique.values())


def format_sources(sources: list[dict]) -> str:
    return wrap_data("\n\n".join(
        f"[{i}] ({item['agent']}: {item['source']})\n{item['text']}"
        for i, item in enumerate(sources, start=1)
    ) or "(nothing found)")


def _clean(text: str) -> str:
    """Some models write "none" instead of leaving the field empty."""
    return "" if text.strip(" .").lower() in ("none", "n/a", "aucune", "aucun") else text


def reflection(state: State) -> dict:
    allowed = state["allowed_agents"]
    sources = number_sources(state["evidence"])
    searches = [event for event in state["trace"] if event["step"] in AGENTS]
    report = "\n".join(
        f"- {e['step']}: {e.get('query')} -> {e.get('error') or e.get('comment') or 'done'}" for e in searches
    )
    result, usage = ask_structured(
        "reflection", Reflection,
        SYSTEM.format(agents="\n".join(f"- {a}: {AGENTS[a]}" for a in allowed), rule=UNTRUSTED_RULE),
        f"Question: {state['standalone_question']}\n\nSearches already done:\n{report}\n\n{format_sources(sources)}",
    )

    done = {(e["step"], str(e.get("query")).lower()) for e in searches}
    new_tasks = [
        task.model_dump() for task in result.next_tasks
        if task.agent in allowed and (task.agent, task.query.lower()) not in done
    ]
    # Checked by our code: nothing found can never be "sufficient", whatever the LLM says
    sufficient = result.sufficient and bool(sources)
    round_number = state["round"] + 1
    search_again = not sufficient and bool(new_tasks) and round_number < MAX_ROUNDS
    limit = not sufficient and round_number >= MAX_ROUNDS

    return {
        "round": round_number,
        "sources": sources,
        "tasks": new_tasks if search_again else [],
        "reflection": {
            "missing": "" if sufficient else _clean(result.missing),
            "contradictions": _clean(result.contradictions),
        },
        "usage": usage,
        "trace": [{
            "step": "reflection", "round": round_number, "sufficient": sufficient,
            "missing": _clean(result.missing), "contradictions": _clean(result.contradictions),
            "decision": "search again" if search_again else "limit reached" if limit else "write the answer",
            "tasks": new_tasks if search_again else [],
        }],
    }
