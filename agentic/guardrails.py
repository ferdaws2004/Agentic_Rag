"""Protections applied before the LLM (question) and around retrieved content."""
import re

from agentic.state import State

MAX_QUESTION_LENGTH = 1000

INJECTION = re.compile(
    r"(ignore|disregard|forget)\s+(\w+\s+){0,3}(instructions?|rules|prompt)"
    r"|(ignore[sz]?|oublie[sz]?)\s+(\w+\s+){0,3}(instructions?|consignes?|règles)"
    r"|(system|developer)\s+prompt|prompt\s+système|jailbreak"
    r"|(reveal|show|print|affiche|révèle)\s+(\w+\s+){0,2}(your|tes|vos)\s+(instructions?|prompt|consignes?)",
    re.IGNORECASE,
)


def looks_like_injection(text: str) -> bool:
    """Detect the most common attempts to give orders to the LLM."""
    return bool(INJECTION.search(text))


def wrap_data(text: str) -> str:
    """Isolate retrieved content. A text cannot close the <data> tag by itself."""
    return "<data>\n" + re.sub(r"</?data>", "", text, flags=re.IGNORECASE) + "\n</data>"


def check_question(state: State) -> dict:
    """First node: empties the results of the previous question, then checks the new one."""
    question = state["question"].strip()
    if not question:
        message = "Please write a question. / Veuillez écrire une question."
    elif len(question) > MAX_QUESTION_LENGTH:
        message = f"Question too long ({MAX_QUESTION_LENGTH} characters maximum). / Question trop longue."
    elif looks_like_injection(question):
        message = (
            "I can only answer questions about tourism in Tunisia. / "
            "Je réponds uniquement aux questions sur le tourisme en Tunisie."
        )
    else:
        message = ""

    return {
        "status": "blocked" if message else "search",
        "answer": message, "warning": "",
        "standalone_question": question, "tasks": [], "sources": [], "problems": [],
        "reflection": {}, "round": 0, "drafts": 0,
        "evidence": None, "usage": None, "trace": None,
    }
