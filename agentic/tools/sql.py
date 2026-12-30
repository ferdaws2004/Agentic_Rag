"""Tool 2: run a SELECT query on the tourism database, in read-only mode."""
import sqlite3
import time

from langchain_core.tools import tool

from agentic import settings

ALLOWED_TABLES = {"regions", "destinations", "activities"}
ALLOWED_FUNCTIONS = {
    "count", "sum", "avg", "min", "max", "total", "round", "abs", "group_concat",
    "lower", "upper", "length", "trim", "substr", "instr", "replace", "like",
    "coalesce", "ifnull", "nullif",
}


def _authorizer(action, arg1, arg2, database, trigger):
    """SQLite calls this before every operation. Anything not listed is refused."""
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and arg1 in ALLOWED_TABLES:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and arg2.lower() in ALLOWED_FUNCTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def _connect() -> sqlite3.Connection:
    """Open the database so that it cannot be modified."""
    connection = sqlite3.connect(f"{settings.DB_PATH.as_uri()}?mode=ro", uri=True)
    connection.set_authorizer(_authorizer)
    deadline = time.monotonic() + settings.SQL_TIMEOUT
    connection.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
    return connection


@tool
def run_sql(query: str) -> dict:
    """Run one read-only SQLite SELECT query on the tables regions, destinations and activities."""
    result = {"sql": query, "columns": [], "rows": [], "error": None}

    if not query.strip().lower().startswith(("select", "with")):
        result["error"] = "Refused: only SELECT queries are allowed."
        return result

    connection = None
    try:
        connection = _connect()
        cursor = connection.execute(query)
        result["columns"] = [column[0] for column in cursor.description]
        result["rows"] = [list(row) for row in cursor.fetchmany(settings.SQL_MAX_ROWS)]
    except (sqlite3.Error, sqlite3.Warning) as exc:
        result["error"] = f"SQL error: {exc}"
    finally:
        if connection is not None:
            connection.close()
    return result
