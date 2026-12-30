"""Bonus: the alternative architecture. ONE agent holds the three tools and decides alone, step by step.

Same model, same tools, same data and same result format as the multi-agent system, so both can be compared.
"""
import threading
import time
from datetime import date

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from agentic.agents.orchestrator import AGENTS, HISTORY_CHARS, HISTORY_TURNS
from agentic.agents.sql import _system_prompt as sql_instructions
from agentic.agents.writer import CITATION, NO_EVIDENCE
from agentic.guardrails import check_question, looks_like_injection, wrap_data
from agentic.llm import UNTRUSTED_RULE, get_llm
from agentic.tools.documents import search_documents
from agentic.tools.sql import run_sql
from agentic.tools.web import search_web

MAX_LLM_CALLS = 6  # protection against infinite loops

SYSTEM = """You are an assistant about tourism, travel, culture, history and geography of Tunisia. Today is {today}.
Politely refuse any other subject without using a tool. If the question is impossible to understand, ask for a clarification.

Tools:
{tools}

Rules:
- Use only the tools that are needed. Read each result, then decide: search again with other words, use another tool, or answer.
- If the question asks about the present situation, use the web tool if you have it: the guides and the database can be outdated.
- Write the document and web queries in English, about the subject only.
- Answer using ONLY the numbered results of the tools. After each fact, cite its source, for example [1] or [2][3].
- Never invent a fact or a source number. If information is missing, say clearly what you did not find.
- If the sources disagree, give one conclusion first, then explain the difference.
- Answer in the language of the question, clearly and concisely. Start with a direct answer.
{rule}
{sql}"""


class _Search:
    """The tools of one question. They number the sources and record what was done."""

    def __init__(self):
        self.sources, self.trace = [], []
        self._lock = threading.Lock()  # the agent can call several tools in parallel

    def _add(self, event: dict, items: list[dict]) -> str:
        with self._lock:
            self.trace.append(event)
            first = len(self.sources) + 1
            self.sources += items
        if event.get("error"):
            return event["error"]
        return wrap_data("\n\n".join(
            f"[{i}] ({item['source']})\n{item['text']}" for i, item in enumerate(items, start=first)
        ) or "(nothing found)")

    def documents(self, query: str) -> str:
        found = search_documents.invoke({"query": query})
        items = [
            {"agent": "documents", "source": f"{p['source']}, page {p['page']}", "url": None, "text": p["text"]}
            for p in found["passages"] if not looks_like_injection(p["text"])
        ]
        return self._add(self._event("documents", query, found, items), items)

    def web(self, query: str) -> str:
        found = search_web.invoke({"query": query})
        items = [
            {"agent": "web", "source": p["title"], "url": p["url"], "text": p["text"]}
            for p in found["results"] if not looks_like_injection(p["title"] + " " + p["text"])
        ]
        event = self._event("web", query, found, items) | {"urls": [item["url"] for item in items]}
        return self._add(event, items)

    def sql(self, query: str) -> str:
        result = run_sql.invoke({"query": query})
        attempt = {"sql": query, "error": result["error"], "rows": len(result["rows"])}
        event = {"step": "sql", "query": "requête écrite par l'agent", "attempts": [attempt]}
        if result["error"]:
            self._add(event, [])
            return result["error"]
        lines = [f"SQL: {query}", f"{len(result['rows'])} row(s)", " | ".join(result["columns"])]
        lines += [" | ".join(str(value) for value in row) for row in result["rows"]]
        return self._add(event, [{
            "agent": "sql", "source": "tourism.db", "url": None, "text": "\n".join(lines), "sql": query,
        }])

    @staticmethod
    def _event(step: str, query: str, found: dict, items: list) -> dict:
        event = {"step": step, "query": query, "found": len(items), "kept": len(items), "comment": ""}
        return event | ({"error": found["error"]} if found["error"] else {})

    def tools(self, names: list[str]) -> list:
        functions = {"documents": self.documents, "sql": self.sql, "web": self.web}
        arguments = {"documents": DocumentQuery, "sql": SqlQuery, "web": WebQuery}
        return [
            StructuredTool.from_function(
                functions[n], name=f"search_{n}", description=AGENTS[n], args_schema=arguments[n],
            ) for n in names
        ]


# What each tool expects. The LLM reads these descriptions.
class DocumentQuery(BaseModel):
    query: str = Field(description="The subject to search, in English")


class SqlQuery(BaseModel):
    query: str = Field(description="One SQLite SELECT query")


class WebQuery(BaseModel):
    query: str = Field(description="The web search, in English")


class SingleAgent:
    """Same interface as Assistant. The memory stays in RAM: the last exchanges of each conversation."""

    def __init__(self):
        self.history: dict[str, list[tuple[str, str]]] = {}

    def ask(self, question: str, conversation: str, agents: list[str] | None = None, on_step=None) -> dict:
        start = time.perf_counter()
        checked = check_question({"question": question})  # same guardrail as the multi-agent system
        result = {"answer": checked["answer"], "status": checked["status"], "warning": "", "sources": [],
                  "trace": [], "usage": [], "round": 0}
        if checked["status"] == "blocked":
            result["trace"] = [{"step": "guardrail", "decision": "question blocked"}]
        else:
            try:
                result |= self._run(checked["standalone_question"], conversation, agents or list(AGENTS), on_step)
            except Exception as exc:  # LLM quota reached, no connection...
                result |= {"status": "error", "error": str(exc)[:500]}
        result["seconds"] = round(time.perf_counter() - start, 1)
        return result

    def _run(self, question: str, conversation: str, names: list[str], on_step) -> dict:
        search = _Search()
        agent = create_agent(
            get_llm(), search.tools(names),
            system_prompt=SYSTEM.format(
                today=date.today(), tools="\n".join(f"- search_{n}: {AGENTS[n]}" for n in names), rule=UNTRUSTED_RULE,
                sql=f"\nFor search_sql:\n{sql_instructions()}" if "sql" in names else "",
            ),
            middleware=[ModelCallLimitMiddleware(run_limit=MAX_LLM_CALLS, exit_behavior="end")],
        )
        past = self.history.setdefault(conversation, [])
        messages = []
        for old_question, old_answer in past[-HISTORY_TURNS:]:
            messages += [("human", old_question), ("ai", CITATION.sub("", old_answer)[:HISTORY_CHARS])]
        messages.append(("human", question))

        new = []
        for update in agent.stream({"messages": messages}, stream_mode="updates"):
            for changes in update.values():
                messages = (changes or {}).get("messages", [])
                new += messages
                for message in messages:
                    if not isinstance(message, ToolMessage):
                        continue
                    if message.status == "error":  # wrong tool name or argument: the LLM reads the error and can correct it
                        search.trace.append({"step": "tool_error", "query": message.name, "error": message.text})
                    elif on_step:
                        on_step(message.name.removeprefix("search_"))

        calls = [m for m in new if isinstance(m, AIMessage) and m.usage_metadata]
        answered = bool(calls) and new[-1] is calls[-1] and bool(new[-1].text.strip())
        # The same check in Python as in the multi-agent system: no citation number that does not exist
        answer = CITATION.sub(
            lambda m: m[0] if 1 <= int(m[1]) <= len(search.sources) else "", new[-1].text
        ) if answered else NO_EVIDENCE
        past.append((question, answer))
        return {
            "answer": answer,
            "warning": "" if answered else "Search limit reached. / Limite de recherche atteinte.",
            "sources": search.sources, "trace": search.trace,
            "round": sum(bool(m.tool_calls) for m in calls),
            "usage": [{
                "step": "single_agent", "input_tokens": m.usage_metadata["input_tokens"],
                "output_tokens": m.usage_metadata["output_tokens"],
            } for m in calls],
        }
