"""The LangGraph graph: who works, and in which order."""
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from agentic.agents.documents import documents_agent
from agentic.agents.orchestrator import orchestrator
from agentic.agents.reflection import reflection
from agentic.agents.sql import sql_agent
from agentic.agents.web import web_agent
from agentic.agents.writer import MAX_DRAFTS, validation, writer
from agentic.guardrails import check_question
from agentic.state import State

AGENT_NODES = {"documents": documents_agent, "sql": sql_agent, "web": web_agent}


def safe(name: str, agent):
    """If an agent crashes, the others continue and the reflection is informed."""
    def run(state):
        try:
            return agent(state)
        except Exception as exc:
            event = {"step": name, "query": state["task"]["query"], "error": f"Agent failed: {str(exc)[:300]}"}
            return {"trace": [event]}
    return run


def start_agents(state: State) -> list[Send]:
    """One Send per task. Several Sends run in parallel."""
    return [
        Send(task["agent"], {"question": state["standalone_question"], "task": task})
        for task in state["tasks"]
    ]


# --- Conditional edges: they read the state and choose the next node ---
def after_check(state: State) -> str:
    return "finish" if state["status"] == "blocked" else "orchestrator"


def after_orchestrator(state: State):
    return start_agents(state) if state["status"] == "search" else "finish"


def after_reflection(state: State):
    return start_agents(state) if state["tasks"] else "writer"


def after_validation(state: State) -> str:
    return "writer" if state["problems"] and state["drafts"] < MAX_DRAFTS else "finish"


def finish(state: State) -> dict:
    """Save the exchange in the memory. A blocked question is not saved."""
    if state["status"] == "blocked":
        return {"trace": [{"step": "guardrail", "decision": "question blocked"}]}
    return {"history": [{"question": state["standalone_question"], "answer": state["answer"]}]}


def build_graph(checkpointer=None):
    graph = StateGraph(State)

    graph.add_node("check_question", check_question)
    graph.add_node("orchestrator", orchestrator)
    for name, agent in AGENT_NODES.items():
        graph.add_node(name, safe(name, agent))
        graph.add_edge(name, "reflection")
    graph.add_node("reflection", reflection)
    graph.add_node("writer", writer)
    graph.add_node("validation", validation)
    graph.add_node("finish", finish)

    agents = list(AGENT_NODES)
    graph.add_edge(START, "check_question")
    graph.add_conditional_edges("check_question", after_check, ["orchestrator", "finish"])
    graph.add_conditional_edges("orchestrator", after_orchestrator, [*agents, "finish"])
    graph.add_conditional_edges("reflection", after_reflection, [*agents, "writer"])
    graph.add_edge("writer", "validation")
    graph.add_conditional_edges("validation", after_validation, ["writer", "finish"])
    graph.add_edge("finish", END)

    return graph.compile(checkpointer=checkpointer)
