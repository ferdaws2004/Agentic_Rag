"""Tool 3: search the web with Tavily for current information."""
import os

from langchain_core.tools import tool
from langchain_tavily import TavilySearch

from agentic import settings


@tool
def search_web(query: str) -> dict:
    """Search the web for current or external information about tourism in Tunisia."""
    if not os.getenv("TAVILY_API_KEY"):
        return {"results": [], "error": "Web search failed: TAVILY_API_KEY is missing in .env"}

    try:
        response = TavilySearch(max_results=settings.WEB_MAX_RESULTS).invoke({"query": query})
    except Exception as exc:  # no result, no connection, invalid key...
        return {"results": [], "error": f"Web search failed: {exc}"}

    if not isinstance(response, dict):  # Tavily returns a text message when nothing is found
        return {"results": [], "error": f"No web result: {response}"}
    if response.get("error"):
        return {"results": [], "error": f"Web search failed: {response['error']}"}

    results = [
        {"title": r["title"], "url": r["url"], "text": r["content"]}
        for r in response.get("results", [])
    ]
    return {"results": results, "error": None}
