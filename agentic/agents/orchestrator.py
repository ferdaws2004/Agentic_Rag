"""Orchestrator: understands the question and decides which agents to use."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from agentic.llm import ask_structured
from agentic.state import State

HISTORY_TURNS = 3       # only the last exchanges, to avoid mixing in old subjects
HISTORY_CHARS = 1000    # per answer

AGENTS = {
    "documents": "PDF travel guides (2020, 2021 and 2026). History, archaeological sites, monuments, itineraries, practical advice.",
    "sql": "a database of regions, destinations (type, UNESCO year, region) and activities (category). Lists, counts, filters, comparisons. A small selection, not a complete or official list.",
    "web": "internet search. Current events, recent changes, opening hours, prices, anything that may have changed since the guides.",
}


class Task(BaseModel):
    agent: Literal["documents", "sql", "web"] = Field(description="The agent to use")
    query: str = Field(description="A short, precise question in English for this agent, 20 words maximum")
    reason: str = Field(description="Why this agent is needed, in one short sentence")


class Plan(BaseModel):
    status: Literal["search", "out_of_scope", "unclear"] = Field(
        description="search: the question can be researched. out_of_scope: not about tourism, travel, culture, "
                    "history or geography of Tunisia. unclear: impossible to understand even with the conversation, for example "
                    "'them' or 'there' when nothing before says what it means"
    )
    standalone_question: str = Field(
        description="The user's question in its original language, rewritten so that it is understandable alone"
    )
    language: str = Field(description="Language of the new question itself, not of the conversation. For example English, French, Arabic")
    message: str = Field(
        description="Only if status is not search: a short polite reply in the user's language, "
                    "to refuse or to ask for a clarification. Otherwise empty"
    )
    tasks: list[Task] = Field(description="One task per agent needed. Empty if status is not search")


SYSTEM = """You are the orchestrator of an assistant about tourism in Tunisia. Today is {today}.
You do not answer the question. You choose which agents must search for the information.

Available agents:
{agents}

Rules:
- Choose only the agents that are really needed. One agent is often enough.
- Choose several agents when the question has several parts, or asks to compare or check information.
- If the question asks about the present situation (today, now, currently, latest) and the web agent is available, use it, even if another agent may know something: the guides and the database can be outdated or incomplete. This does not apply when the question is only about the database itself.
- Write each query as a plain English question, never as SQL, because the documents and the database are in English.
- The document agent compares meanings: its query must describe the subject only, for example "history of the Bardo Museum". Never write "the guide", "mentioned" or the year of the guide in it, because these words attract the wrong pages.
- If the question refers to the conversation ("these places", "and there?"), replace the reference with the exact names.
- If the question is about a new subject, ignore the conversation.
- If a reference cannot be resolved with the conversation, the status is unclear, not out_of_scope: ask what the user means."""


def _conversation(history: list[dict]) -> str:
    turns = [
        f"User: {turn['question']}\nAssistant: {turn['answer'][:HISTORY_CHARS]}"
        for turn in history[-HISTORY_TURNS:]
    ]
    return "\n".join(turns) or "(none)"


def orchestrator(state: State) -> dict:
    allowed = state["allowed_agents"]
    system = SYSTEM.format(
        today=date.today(),
        agents="\n".join(f"- {name}: {AGENTS[name]}" for name in allowed),
    )
    user = f"Conversation so far:\n{_conversation(state.get('history', []))}\n\nNew question: {state['question']}"
    plan, usage = ask_structured("orchestrator", Plan, system, user)

    question = plan.standalone_question or state["question"]
    tasks = [task.model_dump() for task in plan.tasks if task.agent in allowed]
    if plan.status == "search" and not tasks:  # the LLM gave no usable task
        tasks = [{"agent": allowed[0], "query": question, "reason": "Default choice"}]

    return {
        "status": plan.status,
        "standalone_question": question,
        "language": plan.language,
        "answer": "" if plan.status == "search" else plan.message,
        "tasks": tasks if plan.status == "search" else [],
        "usage": usage,
        "trace": [{"step": "orchestrator", "status": plan.status, "question": question, "tasks": tasks}],
    }
