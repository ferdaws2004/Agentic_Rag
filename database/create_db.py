import sqlite3
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
DB_PATH = FOLDER / "tourism.db"

DB_PATH.unlink(missing_ok=True)              # start from a clean database
connection = sqlite3.connect(DB_PATH)
connection.execute("PRAGMA foreign_keys = ON")  # SQLite ignores foreign keys by default

for script in ("schema.sql", "seed.sql"):
    connection.executescript((FOLDER / script).read_text(encoding="utf-8"))
connection.commit()

for table in ("regions", "destinations", "activities"):
    count = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    print(f"{table}: {count} rows")

query = """
SELECT r.name, COUNT(a.activity_id) AS nb_activities
FROM regions r
JOIN destinations d ON d.region_id = r.region_id
JOIN activities a ON a.destination_id = d.destination_id
GROUP BY r.name
ORDER BY nb_activities DESC
"""
for row in connection.execute(query):
    print(row)
connection.close()
