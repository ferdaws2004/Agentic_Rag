"""Entry point used by the terminal, the interface and the tests."""
import sqlite3
import time

from langgraph.checkpoint.sqlite import SqliteSaver

from agentic import settings
from agentic.graph import AGENT_NODES, build_graph


class Assistant:
    def __init__(self, memory_path=settings.ROOT / "memory.db"):
        # The checkpointer saves the state after each node, one conversation per thread_id
        connection = sqlite3.connect(memory_path, check_same_thread=False)
        self.graph = build_graph(SqliteSaver(connection))

    def ask(self, question: str, conversation: str, agents: list[str] | None = None, on_step=None) -> dict:
        """Answer one question. Same conversation id = the assistant remembers.

        on_step(name) is called after each node: the interface uses it to show the progress.
        """
        start = time.perf_counter()
        config = {"configurable": {"thread_id": conversation}}
        try:
            inputs = {"question": question, "allowed_agents": agents or list(AGENT_NODES)}
            for update in self.graph.stream(inputs, config, stream_mode="updates"):
                if on_step:
                    for name in update:
                        on_step(name)
            result = dict(self.graph.get_state(config).values)
        except Exception as exc:  # LLM quota reached, no connection...
            result = {"answer": "", "status": "error", "error": str(exc)[:500], "sources": [], "trace": [], "usage": []}
        result["seconds"] = round(time.perf_counter() - start, 1)
        return result
