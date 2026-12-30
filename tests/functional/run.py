"""Run the functional scenarios with the REAL model, database and web search.

python -m tests.functional.run              run the tests that have no result yet
python -m tests.functional.run T05 T16      run these tests again
"""
import json
import os
import sys
import time
import uuid
from datetime import datetime

from agentic import settings
from agentic.agents import reflection
from agentic.assistant import Assistant
from agentic.llm import DEFAULT_LLM
from tests.functional.scenarios import SCENARIOS, cited_agents

RESULTS = settings.ROOT / "results"
JSON_FILE = RESULTS / "functional_tests.json"
MD_FILE = RESULTS / "functional_tests.md"
SECONDS_PER_CALL = 5  # the free Gemini plan allows about 15 calls per minute


def ask(assistant, question, conversation, agents=None) -> dict:
    """Ask, then wait long enough to stay under the quota per minute."""
    result = assistant.ask(question, conversation, agents)
    time.sleep(max(0, len(result["usage"]) * SECONDS_PER_CALL - result["seconds"]))
    return result


def check(scenario: dict, result: dict) -> list[str]:
    """Return the list of failed rules. Empty list = test passed."""
    used = {e["step"] for e in result["trace"]} & {"documents", "sql", "web"}
    expected, answer = scenario.get("agents", set()), result["answer"].lower()
    failures = []
    if result["status"] != scenario.get("status", "search"):
        failures.append(f"status is {result['status']}")
    if not expected <= used:
        failures.append(f"agent not used: {', '.join(sorted(expected - used))}")
    if scenario.get("exact") and used - expected:
        failures.append(f"useless agent: {', '.join(sorted(used - expected))}")
    for word in scenario.get("words", []):
        options = word if isinstance(word, tuple) else (word,)
        if not any(option.lower() in answer for option in options):
            failures.append(f"not in the answer: {' / '.join(options)}")
    if "check" in scenario and result["status"] == "search" and not scenario["check"](result):
        failures.append("specific rule not respected")
    return failures


def run_scenario(assistant, scenario: dict) -> dict | None:
    conversation = f"test-{uuid.uuid4()}"
    key = os.environ.pop("TAVILY_API_KEY", None) if scenario.get("break_web") else None
    normal_limit = reflection.MAX_ROUNDS
    reflection.MAX_ROUNDS = scenario.get("max_rounds", normal_limit)
    try:
        for question in scenario.get("before", []):
            if ask(assistant, question, conversation)["status"] == "error":
                return None
        result = ask(assistant, scenario["question"], conversation, scenario.get("only"))
    finally:
        reflection.MAX_ROUNDS = normal_limit
        if key:
            os.environ["TAVILY_API_KEY"] = key
    if result["status"] == "error":  # quota or connection: not a result, to be run again
        print("  ERROR:", result["error"][:200])
        return None

    failures = check(scenario, result)
    return {
        "id": scenario["id"], "title": scenario["title"],
        "question": " → ".join([*scenario.get("before", []), scenario["question"]]),
        "expected": scenario["expected"],
        "status": result["status"], "answer": result["answer"],
        "agents": [e["step"] for e in result["trace"] if e["step"] in ("documents", "sql", "web")],
        "sources": [s["url"] or s["source"] for i, s in enumerate(result["sources"], 1) if f"[{i}]" in result["answer"]],
        "rounds": result["round"], "llm_calls": len(result["usage"]), "seconds": result["seconds"],
        "passed": not failures, "failures": failures,
        "date": datetime.now().isoformat(timespec="seconds"), "trace": result["trace"],
    }


def cell(text) -> str:
    return str(text).replace("|", "/").replace("\n", " ")


def observations(result: dict) -> str:
    """Failed rules, and what the trace shows about the reflection loop."""
    notes = list(result["failures"])
    decisions = [e["decision"] for e in result["trace"] if e["step"] == "reflection"]
    if "search again" in decisions:
        notes.append(f"the reflection asked for {decisions.count('search again')} more search round(s)")
    if "limit reached" in decisions:
        notes.append("round limit reached")
    return "; ".join(notes) or "-"


def save(results: dict) -> None:
    RESULTS.mkdir(exist_ok=True)
    JSON_FILE.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    rows = [results[s["id"]] for s in SCENARIOS if s["id"] in results]
    lines = [
        "# Functional tests", "",
        f"Model: {os.getenv('AGENT_LLM', DEFAULT_LLM)}. "
        f"{sum(r['passed'] for r in rows)} passed out of {len(rows)} executed ({len(SCENARIOS)} planned).", "",
        "| ID | Question | Expected behaviour | Actual behaviour | Agents | Sources | Rounds | Result | Observations |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        answer = r["answer"] if len(r["answer"]) <= 300 else r["answer"][:300] + "…"
        lines.append("| " + " | ".join(map(cell, [
            f"{r['id']} {r['title']}", r["question"], r["expected"], f"({r['status']}) {answer}",
            ", ".join(r["agents"]) or "none", ", ".join(r["sources"]) or "none", r["rounds"],
            "PASS" if r["passed"] else "FAIL", observations(r),
        ])) + " |")
    MD_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    results = json.loads(JSON_FILE.read_text(encoding="utf-8")) if JSON_FILE.exists() else {}
    chosen = {name.upper() for name in sys.argv[1:]}
    assistant = Assistant(settings.ROOT / "memory_tests.db")
    errors = 0
    for scenario in SCENARIOS:
        if scenario["id"] not in chosen and (chosen or scenario["id"] in results):
            continue
        print(f"{scenario['id']} {scenario['title']}...", flush=True)
        result = run_scenario(assistant, scenario)
        if result is None:
            errors += 1
            if errors == 2:
                print("Two errors: check your connection or quota, then run the same command again to continue.")
                break
            continue
        results[scenario["id"]] = result
        save(results)  # saved after each test, so nothing is lost
        print("  PASS" if result["passed"] else f"  FAIL: {'; '.join(result['failures'])}")
    print(f"\n{sum(r['passed'] for r in results.values())} passed out of {len(results)} executed. See {MD_FILE}")


if __name__ == "__main__":
    main()
