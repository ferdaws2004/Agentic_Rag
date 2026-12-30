"""Shared by the document and web agents: keep only the relevant results."""
from pydantic import BaseModel, Field

from agentic.guardrails import wrap_data
from agentic.llm import UNTRUSTED_RULE, ask_structured


class Selection(BaseModel):
    relevant: list[int] = Field(description="Numbers of the results that help answer the question, empty if none")
    comment: str = Field(description="One short sentence: what was found, or what is missing")


SYSTEM = f"""You select search results for an assistant about tourism in Tunisia.
Keep every result that contains useful facts for the question. Reject the others.
{UNTRUSTED_RULE}"""


def select_relevant(step: str, query: str, texts: list[str]) -> tuple[list[int], str, list[dict]]:
    """Return the positions of the relevant texts, a comment, and the token usage."""
    numbered = "\n\n".join(f"Result {i}:\n{text}" for i, text in enumerate(texts, start=1))
    selection, usage = ask_structured(
        step, Selection, SYSTEM, f"Question: {query}\n\n{wrap_data(numbered)}"
    )
    positions = sorted({n - 1 for n in selection.relevant if 1 <= n <= len(texts)})
    return positions, selection.comment, usage
