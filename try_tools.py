"""Quick manual check of the 3 tools: python try_tools.py"""
from agentic.tools.documents import search_documents
from agentic.tools.sql import run_sql
from agentic.tools.web import search_web

print("--- 1. DOCUMENTS ---")
answer = search_documents.invoke({"query": "When was the Great Mosque of Kairouan built?"})
print("error:", answer["error"])
for p in answer["passages"]:
    print(p["score"], p["source"], "page", p["page"])

print("\n--- 2. SQL ---")
for query in (
    "SELECT d.name FROM destinations d JOIN regions r ON r.region_id = d.region_id WHERE r.name LIKE 'South%'",
    "SELECT category, COUNT(*) FROM activities GROUP BY category",
    "DELETE FROM activities",
    "WITH x AS (SELECT 1) DELETE FROM activities",
    "SELECT 1; DROP TABLE activities",
    "SELECT * FROM sqlite_master",
    "SELECT nom FROM destinations",
):
    answer = run_sql.invoke({"query": query})
    print(query, "\n   ->", answer["error"] or answer["rows"])

print("\n--- 3. WEB ---")
answer = search_web.invoke({"query": "Tunisia UNESCO World Heritage sites 2026 Sidi Bou Said"})
print("error:", answer["error"])
for r in answer["results"]:
    print(r["title"], "|", r["url"])
