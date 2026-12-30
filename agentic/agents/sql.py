"""SQL agent: writes a SELECT query, runs it, and corrects it if it fails or finds nothing."""
from pydantic import BaseModel, Field

from agentic import settings
from agentic.llm import ask_structured
from agentic.state import AgentInput
from agentic.tools.sql import run_sql

MAX_ATTEMPTS = 3


class SqlQuery(BaseModel):
    sql: str = Field(description="One SQLite SELECT query")


SYSTEM = """You write SQLite queries for a database about tourism in Tunisia.

{schema}

Values of regions.name: {regions}
Values of destinations.name: {destinations}

Rules:
- Write one SELECT query. You can use JOIN, WHERE, GROUP BY, ORDER BY and COUNT, SUM, AVG, MIN, MAX.
- Return readable names, not only identifiers.
- "The south" means every region whose name starts with 'South'. Do the same for the north and the centre.
- For text filters, use LIKE.
- Never replace a place or a name of the question with another one, even if it is not in the lists above."""


def _system_prompt() -> str:
    schema = (settings.ROOT / "database" / "schema.sql").read_text(encoding="utf-8")
    names = {
        table: ", ".join(row[0] for row in run_sql.invoke({"query": f"SELECT name FROM {table}"})["rows"])
        for table in ("regions", "destinations")
    }
    return SYSTEM.format(schema=schema, **names)


def sql_agent(state: AgentInput) -> dict:
    query = state["task"]["query"]
    system, prompt = _system_prompt(), f"Question: {query}"
    usage, attempts = [], []

    for _ in range(MAX_ATTEMPTS):
        generated, tokens = ask_structured("sql", SqlQuery, system, prompt)
        usage += tokens
        result = run_sql.invoke({"query": generated.sql})
        if any(a["sql"] == result["sql"] for a in attempts):  # the LLM confirms its query: no need to insist
            break
        attempts.append({"sql": result["sql"], "error": result["error"], "rows": len(result["rows"])})
        if result["rows"]:
            break
        # The problem goes back to the LLM, which can then correct its query
        if result["error"]:
            problem = f"{result['error']}\nCorrect it."
        else:
            problem = ("It returned 0 row. If a filter or a join is wrong, correct it. "
                       "If the database simply does not contain this, write exactly the same query again.")
        prompt += f"\n\nPrevious query:\n{result['sql']}\n{problem}"

    evidence = []
    if not result["error"]:  # 0 row is also an answer: the database does not contain it
        lines = [f"Question: {query}", f"SQL: {result['sql']}", f"{len(result['rows'])} row(s)", " | ".join(result["columns"])]
        lines += [" | ".join(str(value) for value in row) for row in result["rows"]]
        evidence = [{
            "agent": "sql", "source": "tourism.db", "url": None,
            "text": "\n".join(lines), "sql": result["sql"],
        }]
    event = {"step": "sql", "query": query, "attempts": attempts}
    return {"evidence": evidence, "usage": usage, "trace": [event]}
