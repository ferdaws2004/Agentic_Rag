# Assistant Agentic RAG multi-sources : tourisme en Tunisie

Projet du module **Prompt Engineering & Agentic IA** (5ème année Génie Informatique DS, AU 2026/2027).

L'assistant répond aux questions sur le tourisme en Tunisie à partir de **trois sources** : des guides PDF, une base SQL et le Web. Un orchestrateur choisit les agents utiles, évalue leurs résultats, relance une recherche si nécessaire et cite ses sources.

Ce projet prolonge un [RAG classique](https://github.com/ferdaws2004/MiniProjet_RAG), conservé sans modification dans `classical_rag/`. Il sert de source documentaire et de référence pour la comparaison.

## 1. Architecture multi-agent

```mermaid
flowchart TD
    Q([Question]) --> G[Garde-fou]
    G -- bloquée --> F([Réponse])
    G --> O[Orchestrateur]
    O -- hors sujet ou ambiguë --> F
    O --> D[Agent documents<br/>ChromaDB]
    O --> S[Agent SQL<br/>SQLite, lecture seule]
    O --> W[Agent Web<br/>Tavily]
    D --> R{Réflexion}
    S --> R
    W --> R
    R -- "insuffisant (3 tours max.)" --> D
    R -- insuffisant --> S
    R -- insuffisant --> W
    R -- suffisant --> E[Rédaction]
    E --> V{Validation}
    V -- "problème (1 correction max.)" --> E
    V -- correct --> F
```

L'orchestrateur lance seulement les agents nécessaires, en parallèle s'il y en a plusieurs.

| Rôle | Fichier | Fonctionnement |
|---|---|---|
| Orchestrateur | `agentic/agents/orchestrator.py` | Le LLM comprend la question, choisit les agents et écrit leurs requêtes |
| Agent documents | `agentic/agents/documents.py` | Utilise le retriever du RAG d'origine, garde les passages utiles avec leur page |
| Agent SQL | `agentic/agents/sql.py` | Écrit une requête `SELECT`, la corrige en cas d'erreur (3 essais max.) |
| Agent Web | `agentic/agents/web.py` | Cherche avec Tavily, garde les pages utiles avec leur URL |
| Réflexion | `agentic/agents/reflection.py` | Juge les preuves, détecte les manques et les contradictions, relance les agents |
| Rédaction et validation | `agentic/agents/writer.py` | Écrit la réponse avec citations, puis les vérifie |
| Graphe LangGraph | `agentic/graph.py`, `agentic/state.py` | Nœuds, transitions conditionnelles et état partagé |
| Mémoire | `agentic/assistant.py` | Checkpointer SQLite, une conversation par `thread_id` |
| Garde-fous | `agentic/guardrails.py` | Questions invalides, injections de prompt, contenu externe isolé |

### Base de données

```mermaid
erDiagram
    REGIONS ||--o{ DESTINATIONS : contient
    DESTINATIONS ||--o{ ACTIVITIES : propose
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

Les requêtes générées sont protégées par plusieurs barrières : `SELECT` uniquement, base ouverte en lecture seule, contrôle de chaque opération par SQLite (`set_authorizer`), 50 lignes et 2 secondes au maximum.

### Bonus : architecture Single-Agent

`agentic/single_agent.py` contient l'architecture alternative : un seul agent avec les trois outils. Elle se choisit dans la barre latérale de l'application et participe aux expériences.

### Bonus : serveur MCP

`mcp_server.py` publie les trois outils avec le protocole **MCP** (Model Context Protocol). Une autre application peut donc les utiliser sans connaître notre code.

| Outil MCP | Rôle |
|---|---|
| `search_guides` | Recherche dans les guides PDF |
| `query_database` | Requête `SELECT` sur la base, avec les mêmes protections que l'agent SQL |
| `search_tourism_web` | Recherche Web |

Démonstration : `python mcp_demo.py`. Ce client démarre le serveur, demande la liste des outils, les appelle, puis vérifie qu'une requête `DELETE` est refusée.

Pour connecter un client MCP (Claude Desktop par exemple), ajoutez à sa configuration, avec vos chemins :

```json
{
  "mcpServers": {
    "tunisia-tourism": {
      "command": "C:\\chemin\\Agentic_Rag\\.venv\\Scripts\\python.exe",
      "args": ["C:\\chemin\\Agentic_Rag\\mcp_server.py"]
    }
  }
}
```

## 2. Installation (Windows / PowerShell)

Prérequis : **Python 3.11 ou plus récent** et **[Ollama](https://ollama.com/download)** lancé (il calcule les embeddings).

```powershell
git clone https://github.com/ferdaws2004/Agentic_Rag.git
cd Agentic_Rag
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
ollama pull nomic-embed-text
```

**Clés API** (gratuites) : copiez le modèle, puis écrivez vos clés dans `.env`. Ce fichier n'est jamais publié.

```powershell
Copy-Item .env.example .env
```

**Index des documents**, à construire une seule fois :

```powershell
cd classical_rag
python -m src.vector_store
cd ..
```

**Base SQL** : `database/tourism.db` est fournie. Pour la recréer à partir de `schema.sql` et `seed.sql` :

```powershell
python database\create_db.py
```

## 3. Exécution

```powershell
python -m streamlit run app.py     # interface, http://127.0.0.1:8501
python ask.py                      # conversation dans le terminal
```

Sous chaque réponse, « Sources » montre les pages, requêtes SQL et liens cités. « Détails de l'exécution » montre les agents choisis, leurs requêtes, les décisions de la réflexion, les tokens et le temps.

## 4. Tests

```powershell
python -m pytest tests -q            # tests automatiques, sans LLM ni Internet
python -m tests.functional.run       # 20 scénarios fonctionnels avec le vrai LLM
```

Résultats fonctionnels : **19 réussis sur 20**, voir `results/` (18 sur 20 le 30/12/2026, puis T17 réussi le 31/12 après correction du code).
- **T10** : résultat instable. Le LLM formule sa recherche différemment à chaque exécution et certains sites Web sont périmés.
- **T17** : la réponse était juste, mais la réflexion avait jugé « suffisante » une recherche vide. Le code a été corrigé, puis le test a réussi.

## 5. Comparaison RAG classique et Agentic RAG

```powershell
python -m evaluation.run         # 15 questions, 6 configurations, reprend où il s'est arrêté
python -m evaluation.report      # tableaux et graphiques dans results/
```

Toutes les configurations utilisent le même LLM, le même index et le même Top-K. Un second modèle note les réponses par rapport à des réponses de référence (`evaluation/questions.json`).

### Résultats (30 et 31/12/2026, 15 questions, 90 réponses)

| Configuration | Exactitude | Hallucination | Temps moyen | Appels LLM | Tokens / question |
|---|---|---|---|---|---|
| RAG classique | 50 % | 0 % | 6,4 s | 1,0 | 952 |
| Agentic, documents | 57 % | 0 % | 14,5 s | 4,5 | 3 066 |
| Agentic, documents + SQL | 83 % | 27 % → 7 % | 14,4 s | 5,3 | 3 157 |
| Agentic, documents + Web | 80 % → 77 % | 0 % | 13,7 s | 5,5 | 6 927 |
| Agentic, 3 sources | 93 % → 97 % | 13 % → 7 % | 17,2 s | 5,6 | 5 462 |
| Single-Agent, 3 sources (bonus) | 100 % | 27 % → 13 % | 6,9 s | 2,4 | 4 017 |

« A → B » : note du juge, puis note après vérification manuelle (`evaluation/manual_review.json`).

- Sur les 7 questions documentaires, les deux systèmes ont 100 % d'exactitude, mais l'agentique coûte 3,2 fois plus de tokens. Le gain vient des nouvelles sources.
- Avec 15 questions et une seule exécution, ces chiffres sont des indications, pas des preuves statistiques.

![Mesures](results/experiments_metrics.png)

Détails : `results/experiments.md`.

## 6. Structure

```
├── app.py                 interface Streamlit
├── ask.py                 version terminal
├── mcp_server.py          bonus : outils publiés avec MCP (démonstration : mcp_demo.py)
├── agentic/               système agentique : graphe, agents, outils, garde-fous
├── classical_rag/         RAG d'origine, inchangé
├── database/              schema.sql, seed.sql, create_db.py, tourism.db
├── evaluation/            questions, configurations, juge, rapport
├── tests/                 tests automatiques et scénarios fonctionnels
└── results/               résultats mesurés
```

## 7. Limites connues

- Le LLM n'est pas déterministe : deux exécutions peuvent donner des réponses différentes.
- L'offre gratuite de Gemini limite le nombre de requêtes par minute et par jour.
- La base SQL est une petite sélection, pas une liste officielle.
- Les pages Web peuvent être périmées ou se contredire.
