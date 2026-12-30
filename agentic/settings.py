"""Paths and settings shared by the whole agentic system."""
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
CLASSICAL_RAG = ROOT / "classical_rag"
DB_PATH = ROOT / "database" / "tourism.db"

load_dotenv(ROOT / ".env")

# Lets us import the original project (config, src...) without changing it
if str(CLASSICAL_RAG) not in sys.path:
    sys.path.insert(0, str(CLASSICAL_RAG))

DOC_TOP_K = 4        # same value as the classical RAG, for a fair comparison
SQL_MAX_ROWS = 50
SQL_TIMEOUT = 2.0    # seconds
WEB_MAX_RESULTS = 5
