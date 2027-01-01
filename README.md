# Multi-source Agentic RAG assistant: tourism in Tunisia

Project for the **Prompt Engineering & Agentic IA** module (5th year, Computer Science Engineering, Data Science, 2026/2027).

The assistant answers questions about tourism in Tunisia from **three sources**: PDF guides, a SQL database and the web. An orchestrator chooses the useful agents, evaluates their results, searches again if necessary and cites its sources.

This project extends a [classical RAG](https://github.com/ferdaws2004/MiniProjet_RAG), kept unchanged in `classical_rag/`. It provides the document source and the baseline for the comparison.

## 1. Multi-agent architecture

```mermaid
flowchart TD
    Q([Question]) --> G[Guardrail]
    G -- blocked --> F([Answer])
    G --> O[Orchestrator]
    O -- out of scope or ambiguous --> F
    O --> D[Document agent<br/>ChromaDB]
    O --> S[SQL agent<br/>SQLite, read-only]
    O --> W[Web agent<br/>Tavily]
    D --> R{Reflection}
    S --> R
    W --> R
    R -- "insufficient (3 rounds max.)" --> D
    R -- insufficient --> S
    R -- insufficient --> W
    R -- sufficient --> E[Writer]
    E --> V{Validation}
    V -- "problem (1 correction max.)" --> E
    V -- correct --> F
```

The orchestrator starts only the agents it considers necessary, in parallel when there are several.

| Role | File | How it works |
|---|---|---|
| Orchestrator | `agentic/agents/orchestrator.py` | The LLM understands the question, chooses the agents and writes their queries |
| Document agent | `agentic/agents/documents.py` | Uses the retriever of the original RAG, keeps the useful passages with their page |
| SQL agent | `agentic/agents/sql.py` | Writes a `SELECT` query and corrects it after an error (3 attempts max.) |
| Web agent | `agentic/agents/web.py` | Searches with Tavily, keeps the useful pages with their URL |
| Reflection | `agentic/agents/reflection.py` | Judges the evidence, detects gaps and contradictions, calls the agents again |
| Writer and validation | `agentic/agents/writer.py` | Writes the answer with citations, then checks them |
| LangGraph graph | `agentic/graph.py`, `agentic/state.py` | Nodes, conditional edges and shared state |
| Memory | `agentic/assistant.py` | SQLite checkpointer, one conversation per `thread_id` |
| Guardrails | `agentic/guardrails.py` | Invalid questions, prompt injections, isolated external content |

### Database

```mermaid
erDiagram
    REGIONS ||--o{ DESTINATIONS : contains
    DESTINATIONS ||--o{ ACTIVITIES : offers
    REGIONS {
        int region_id PK
        text name
        text description
    }
    DESTINATIONS {
        int destination_id PK
        text name
        text type
        text description
        int unesco_year
        int region_id FK
    }
    ACTIVITIES {
        int activity_id PK
        text name
        text category
        text description
        int destination_id FK
    }
```

Several barriers protect the database from generated queries: `SELECT` only, database opened in read-only mode, every operation checked by SQLite (`set_authorizer`), 50 rows and 2 seconds at most.

### Bonus: Single-Agent architecture

`agentic/single_agent.py` contains the alternative architecture: a single agent with the three tools. It can be selected in the sidebar of the application and is included in the experiments.

### Bonus: MCP server

`mcp_server.py` exposes the three tools through **MCP** (Model Context Protocol), so another application can use them without knowing our code.

| MCP tool | Role |
|---|---|
| `search_guides` | Searches the PDF guides |
| `query_database` | Runs a `SELECT` query on the database, with the same protections as the SQL agent |
| `search_tourism_web` | Searches the web |

Demonstration: `python mcp_demo.py`. This client starts the server, asks for the list of tools, calls them, then checks that a `DELETE` query is refused.

To connect an MCP client (Claude Desktop, for example), add this to its configuration, with your own paths:

```json
{
  "mcpServers": {
    "tunisia-tourism": {
      "command": "C:\\path\\Agentic_Rag\\.venv\\Scripts\\python.exe",
      "args": ["C:\\path\\Agentic_Rag\\mcp_server.py"]
    }
  }
}
```

## 2. Installation (Windows / PowerShell)

Requirements: **Python 3.11 or later** and **[Ollama](https://ollama.com/download)** running (it computes the embeddings).

```powershell
git clone https://github.com/ferdaws2004/Agentic_Rag.git
cd Agentic_Rag
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
ollama pull nomic-embed-text
```

**API keys** (free): copy the template, then write your keys in `.env`. This file is never published.

```powershell
Copy-Item .env.example .env
```

**Document index**, to build only once:

```powershell
cd classical_rag
python -m src.vector_store
cd ..
```

**SQL database**: `database/tourism.db` is provided. To recreate it from `schema.sql` and `seed.sql`:

```powershell
python database\create_db.py
```

## 3. Running the application

```powershell
python -m streamlit run app.py     # interface, http://127.0.0.1:8501
python ask.py                      # conversation in the terminal
```

The interface labels are in French. Under each answer, "Sources" shows the cited pages, SQL queries and links. "Détails de l'exécution" (execution details) shows the selected agents, their queries, the reflection decisions, the tokens and the time.

## 4. Tests

```powershell
python -m pytest tests -q            # automatic tests, without LLM or Internet
python -m tests.functional.run       # 20 functional scenarios with the real LLM
```

Functional results: **19 passed out of 20**, see `results/` (18 out of 20 on 30/12/2026, then T17 passed on 31/12 after a correction in the code).
- **T10**: unstable result. The LLM words its search differently in each run, and some websites are outdated.
- **T17**: the answer was right, but reflection had judged an empty search "sufficient". The code was corrected, then the test passed.

## 5. Classical RAG and Agentic RAG comparison

```powershell
python -m evaluation.run         # 15 questions, 6 configurations, resumes where it stopped
python -m evaluation.report      # tables and graphs in results/
```

All configurations use the same LLM, the same index and the same Top-K. A second model grades the answers against reference answers (`evaluation/questions.json`).

### Results (30 and 31/12/2026, 15 questions, 90 answers)

| Configuration | Accuracy | Hallucination | Mean time | LLM calls | Tokens / question |
|---|---|---|---|---|---|
| Classical RAG | 50% | 0% | 6.4 s | 1.0 | 952 |
| Agentic, documents | 57% | 0% | 14.5 s | 4.5 | 3,066 |
| Agentic, documents + SQL | 83% | 27% → 7% | 14.4 s | 5.3 | 3,157 |
| Agentic, documents + web | 80% → 77% | 0% | 13.7 s | 5.5 | 6,927 |
| Agentic, 3 sources | 93% → 97% | 13% → 7% | 17.2 s | 5.6 | 5,462 |
| Single-Agent, 3 sources (bonus) | 100% | 27% → 13% | 6.9 s | 2.4 | 4,017 |

"A → B": the judge's grade, then the grade after manual review (`evaluation/manual_review.json`).

- On the 7 document questions, both systems reach 100% accuracy, but the agentic system uses 3.2 times more tokens. The gain comes from the new sources.
- With 15 questions and a single run, these figures are indications, not statistical proof.

![Measurements](results/experiments_metrics.png)

Details: `results/experiments.md` (in French).

## 6. Structure

```
├── app.py                 Streamlit interface
├── ask.py                 terminal version
├── mcp_server.py          bonus: tools exposed through MCP (demonstration: mcp_demo.py)
├── agentic/               agentic system: graph, agents, tools, guardrails
├── classical_rag/         original RAG, unchanged
├── database/              schema.sql, seed.sql, create_db.py, tourism.db
├── evaluation/            questions, configurations, judge, report
├── tests/                 automatic tests and functional scenarios
└── results/               measured results
```

## 7. Known limits

- The LLM is not deterministic: two runs can give different answers.
- The free Gemini tier limits the number of requests per minute and per day.
- The SQL database is a small selection, not an official list.
- Web pages can be outdated or contradict each other.
