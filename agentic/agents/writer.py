"""Writer: produces the final answer from the evidence. Validation: checks it."""
import re

from pydantic import BaseModel, Field

from agentic.agents.reflection import format_sources
from agentic.llm import UNTRUSTED_RULE, ask_structured, ask_text
from agentic.state import State

MAX_DRAFTS = 2
CITATION = re.compile(r"\[(\d+)\]")

NO_EVIDENCE = (
    "I could not find this information in my sources. / "
    "Je n'ai pas trouvé cette information dans mes sources."
)

WRITER = f"""You are an assistant about tourism in Tunisia. Answer using ONLY the numbered sources.

Rules:
- After each fact, cite the source that states exactly this fact, for example [1] or [2][3].
- Never invent a fact or a source number. Do not add a list of sources at the end.
- Only sources marked 'sql' come from the database.
- Start with a direct answer to the question. Give details after it.
- If the sources disagree, still give one conclusion first: the version supported by the most recent facts. Then explain the difference in one or two sentences. Do not just list all the versions.
- If information is missing, say clearly what you did not find.
- If a source gives the information in other words or for a narrower scope, use it and state its scope. Do not call it missing.
- Answer in the requested language, even if the sources use another one. Be clear and concise.
{UNTRUSTED_RULE}"""


def writer(state: State) -> dict:
    sources = state["sources"]
    if not sources:
        return {"answer": NO_EVIDENCE, "trace": [{"step": "writer", "sources": 0}]}

    notes = [f"{name}: {text}" for name, text in state["reflection"].items() if text]
    if state["problems"]:
        notes += ["Your previous answer:", state["answer"], "Correct these problems:", *state["problems"]]
    user = (
        f"Question: {state['standalone_question']}\n\n{format_sources(sources)}\n\n" + "\n".join(notes)
        + f"\n\nWrite the answer in this language: {state['language']}"
    )

    answer, usage = ask_text("writer", WRITER, user)
    draft = state["drafts"] + 1
    return {
        "answer": answer, "drafts": draft, "usage": usage,
        "trace": [{"step": "writer", "draft": draft, "sources": len(sources)}],
    }


class Validation(BaseModel):
    problems: list[str] = Field(
        description="Each statement that its cited source does not support, with the reason. Empty if all is correct"
    )


VALIDATOR = f"""You check an answer against its numbered sources.
Report a problem only if a statement is not supported by the source it cites, contradicts it, or has no citation.
Do not report style, translation or missing details. A sentence saying that information was not found needs no citation.
{UNTRUSTED_RULE}"""


def validation(state: State) -> dict:
    """First a check in Python (citation numbers), then a check by the LLM (meaning)."""
    if not state["sources"]:
        return {"trace": [{"step": "validation", "problems": []}]}

    answer, usage = state["answer"], []
    cited = {int(n) for n in CITATION.findall(answer)}
    invalid = sorted(n for n in cited if not 1 <= n <= len(state["sources"]))
    if invalid:
        problems = [f"Source {n} does not exist." for n in invalid]
    elif not cited and not state["reflection"].get("missing"):
        problems = ["The answer has no citation."]
    else:
        result, usage = ask_structured(
            "validation", Validation, VALIDATOR,
            f"Question: {state['standalone_question']}\n\n{format_sources(state['sources'])}\n\nAnswer to check:\n{answer}",
        )
        problems = result.problems

    update = {"problems": problems, "usage": usage, "trace": [{"step": "validation", "problems": problems}]}
    if problems and state["drafts"] >= MAX_DRAFTS:  # no more corrections: be honest with the user
        update["answer"] = CITATION.sub(lambda m: "" if int(m[1]) in invalid else m[0], answer)
        update["warning"] = "Some statements could not be fully verified. / Certaines affirmations n'ont pas pu être vérifiées."
    return update
