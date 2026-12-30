"""Streamlit interface of the Agentic RAG: streamlit run app.py"""
import uuid

import pandas as pd
import streamlit as st

from agentic.assistant import Assistant
from agentic.single_agent import SingleAgent

st.set_page_config(page_title="Assistant Tourisme en Tunisie", page_icon="🏛️", layout="wide")

AGENT_LABELS = {"documents": "📄 Documents", "sql": "🗄️ Base SQL", "web": "🌐 Web"}
STEP_LABELS = {
    "check_question": "🛡️ Question vérifiée",
    "orchestrator": "🧭 Agents choisis",
    "documents": "📄 Documents consultés",
    "sql": "🗄️ Base de données interrogée",
    "web": "🌐 Web consulté",
    "reflection": "🔎 Résultats évalués",
    "writer": "✍️ Réponse rédigée",
    "validation": "✅ Citations vérifiées",
}
EXAMPLES = [
    "Quand la Grande Mosquée de Kairouan a-t-elle été construite ?",
    "Quelle région propose le plus d'activités ?",
    "Combien de sites UNESCO la Tunisie compte-t-elle ? Compare les guides et le web.",
]


@st.cache_resource
def get_assistant(architecture: str) -> Assistant | SingleAgent:
    return Assistant() if architecture == "Multi-Agent" else SingleAgent()


def new_conversation() -> None:
    st.session_state.current = str(uuid.uuid4())


def plain(text: str) -> str:
    """Streamlit reads $ as a formula and [ ] as links: we want plain text."""
    return text.replace("$", "\\$").replace("[", "\\[").replace("]", "\\]")


# ---------- Display of one answer ----------
def show_sources(result: dict) -> None:
    cited = [
        (i, source) for i, source in enumerate(result["sources"], start=1) if f"[{i}]" in result["answer"]
    ]
    if not cited:
        return
    used = {source["agent"] for _, source in cited}
    st.caption("Sources utilisées : " + " · ".join(label for name, label in AGENT_LABELS.items() if name in used))

    with st.expander(f"Sources ({len(cited)})"):
        for i, source in cited:
            label = f"**[{i}]** {AGENT_LABELS[source['agent']]} — "
            if source["url"] and source["url"].startswith(("http://", "https://")):
                st.markdown(f"{label}[{plain(source['source'])}](<{source['url']}>)")
            else:
                st.markdown(label + plain(source["source"]))
            if source["agent"] == "sql":
                st.code(source["sql"], language="sql")
            else:
                st.caption(plain(source["text"][:300]) + "…")


def show_event(event: dict) -> None:
    step = event["step"]
    if step == "guardrail":
        st.markdown("**🛡️ Garde-fou** : question bloquée avant tout appel au LLM")
    elif step == "orchestrator":
        st.markdown(f"**🧭 Orchestrateur** : {plain(event['question'])}")
        for task in event["tasks"]:
            st.markdown(f"- {AGENT_LABELS[task['agent']]} : {plain(task['query'])}  \n  *{plain(task['reason'])}*")
    elif step in AGENT_LABELS:
        st.markdown(f"**{AGENT_LABELS[step]}** : {plain(event['query'])}")
        if event.get("error"):
            st.error(event["error"])
        elif step == "sql":
            for attempt in event["attempts"]:
                st.code(attempt["sql"], language="sql")
                st.caption(attempt["error"] or f"{attempt['rows']} ligne(s)")
        else:
            st.caption(f"{event['kept']} résultat(s) utile(s) sur {event['found']}. {plain(event['comment'])}")
            for url in event.get("urls", []):
                st.caption(url)
    elif step == "tool_error":
        st.markdown(f"**⚠️ Appel d'outil refusé** : {plain(event['query'])}")
        st.caption(plain(event["error"]))
    elif step == "reflection":
        decisions = {
            "search again": "nouvelle recherche", "limit reached": "limite de tours atteinte",
            "write the answer": "preuves transmises à la rédaction",
        }
        st.markdown(f"**🔎 Réflexion, tour {event['round']}** : {decisions[event['decision']]}")
        if event["missing"]:
            st.caption(f"Manque : {plain(event['missing'])}")
        if event["contradictions"]:
            st.caption(f"Contradictions : {plain(event['contradictions'])}")
        for task in event["tasks"]:
            st.markdown(f"- {AGENT_LABELS[task['agent']]} : {plain(task['query'])}")
    elif step == "writer":
        st.markdown(f"**✍️ Rédaction** : version {event.get('draft', 1)}, {event['sources']} source(s) disponible(s)")
    elif step == "validation":
        problems = event["problems"]
        st.markdown("**✅ Validation** : " + ("problèmes trouvés" if problems else "aucun problème"))
        for problem in problems:
            st.caption(plain(problem))


def show_trace(result: dict) -> None:
    if not result["trace"]:
        return
    with st.expander("Détails de l'exécution"):
        usage = result["usage"]
        columns = st.columns(5)
        columns[0].metric("Durée", f"{result['seconds']} s")
        columns[1].metric("Appels LLM", len(usage))
        columns[2].metric("Tokens entrée", sum(u["input_tokens"] for u in usage))
        columns[3].metric("Tokens sortie", sum(u["output_tokens"] for u in usage))
        columns[4].metric("Tours de recherche", result["round"])
        for event in result["trace"]:
            show_event(event)
        if usage:
            st.dataframe(pd.DataFrame(usage), hide_index=True)


def show_answer(result: dict) -> None:
    if result["status"] == "error":
        st.error("Le service n'a pas pu répondre. Réessayez dans une minute.")
        st.caption(result["error"])
        return
    if result["status"] == "search":
        st.markdown(result["answer"].replace("$", "\\$"))
    else:
        st.info(result["answer"])
    if result.get("warning"):
        st.warning(result["warning"])
    show_sources(result)
    show_trace(result)


# ---------- State of the session ----------
if "conversations" not in st.session_state:
    st.session_state.conversations = {}  # id -> list of (question, result)
    new_conversation()
messages = st.session_state.conversations.get(st.session_state.current, [])

# ---------- Sidebar ----------
with st.sidebar:
    st.header("🏛️ Tourisme en Tunisie")
    st.button("➕ Nouvelle conversation", on_click=new_conversation, width="stretch", type="primary")
    if st.session_state.conversations:
        st.subheader("Conversations")
    for key, content in reversed(st.session_state.conversations.items()):
        title = content[0][0][:40]
        if st.button(title, key=key, width="stretch", disabled=key == st.session_state.current):
            st.session_state.current = key
            st.rerun()
    architecture = st.radio(
        "Architecture", ["Multi-Agent", "Single-Agent"], on_change=new_conversation,
        help="Multi-Agent : un orchestrateur et trois agents spécialisés. Single-Agent : un seul agent avec les trois outils.",
    )
    st.subheader("Sources disponibles")
    st.markdown("- 📄 3 guides PDF\n- 🗄️ Base SQL : régions, destinations, activités\n- 🌐 Recherche web")

# ---------- Chat ----------
st.title("Assistant Tourisme en Tunisie")
st.caption("Un orchestrateur choisit les agents utiles, vérifie leurs résultats et cite ses sources.")

question = st.chat_input("Posez votre question sur le tourisme en Tunisie")
if not messages and not question:
    st.markdown("**Exemples de questions**")
    for example in EXAMPLES:
        if st.button(example):
            question = example

for old_question, old_result in messages:
    st.chat_message("user", avatar="🧳").markdown(plain(old_question))
    with st.chat_message("assistant", avatar="🏛️"):
        show_answer(old_result)

if question:
    st.chat_message("user", avatar="🧳").markdown(plain(question))
    with st.chat_message("assistant", avatar="🏛️"):
        with st.status("Recherche en cours…", expanded=True) as status:
            result = get_assistant(architecture).ask(
                question, st.session_state.current,
                on_step=lambda name: st.write(STEP_LABELS[name]) if name in STEP_LABELS else None,
            )
            status.update(label=f"Terminé en {result['seconds']} s", state="complete", expanded=False)
    st.session_state.conversations.setdefault(st.session_state.current, []).append((question, result))
    st.rerun()
