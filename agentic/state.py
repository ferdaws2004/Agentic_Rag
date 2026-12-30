"""The shared state: the information that travels through the graph."""
from typing import Annotated, TypedDict


def add_items(old: list, new: list | None) -> list:
    """Agents run in parallel: each one ADDS its results. None empties the list (new question)."""
    return [] if new is None else old + new


class State(TypedDict, total=False):
    # Input
    question: str                 # what the user typed
    allowed_agents: list[str]     # all three by default, fewer for the experiments

    # Decisions of the orchestrator and of the reflection
    standalone_question: str      # the question, understandable without the conversation
    language: str                 # language of the question, so that the answer uses the same one
    status: str                   # search, out_of_scope, unclear or blocked
    tasks: list[dict]
    round: int                    # number of search rounds done
    reflection: dict              # what is missing or contradictory

    # Results
    evidence: Annotated[list[dict], add_items]
    sources: list[dict]           # evidence without duplicates, numbered [1], [2]...
    drafts: int                   # number of answers written
    problems: list[str]           # what the validation found in the last answer
    answer: str
    warning: str

    # Follow-up of the execution
    trace: Annotated[list[dict], add_items]
    usage: Annotated[list[dict], add_items]

    # Memory: kept from one question to the next
    history: Annotated[list[dict], add_items]


class AgentInput(TypedDict):
    """What one agent receives: the question and its own task."""
    question: str
    task: dict
