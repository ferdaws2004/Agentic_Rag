"""Run the experiments. Everything is saved after each question, so the script can be stopped and resumed.

python -m evaluation.run                          all configurations
python -m evaluation.run classical agentic_docs   only these ones
"""
import json
import sys
import time
from datetime import datetime

from agentic import settings
from agentic.assistant import Assistant
from agentic.single_agent import SingleAgent
from evaluation.judge import grade, is_graded
from evaluation.systems import CONFIGURATIONS, ask_agentic, ask_classical

RESULTS_FILE = settings.ROOT / "results" / "experiments.json"
QUESTIONS_FILE = settings.ROOT / "evaluation" / "questions.json"
SECONDS_PER_CALL = 5  # the free Gemini plan allows about 15 calls per minute


def load(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def main() -> None:
    chosen = sys.argv[1:] or list(CONFIGURATIONS)
    unknown = set(chosen) - set(CONFIGURATIONS)
    if unknown:
        sys.exit(f"Unknown configuration: {unknown}. Choose from {list(CONFIGURATIONS)}")

    questions = load(QUESTIONS_FILE, [])
    results = load(RESULTS_FILE, {})
    RESULTS_FILE.parent.mkdir(exist_ok=True)
    multi, single = Assistant(settings.ROOT / "memory_tests.db"), SingleAgent()

    def save():
        RESULTS_FILE.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    judge_failures = 0
    for name in chosen:
        label, agents = CONFIGURATIONS[name]
        for question in questions:
            key = f"{name}/{question['id']}"
            if key not in results:
                try:
                    if name == "classical":
                        output = ask_classical(question["question"])
                    else:
                        output = ask_agentic(single if name == "single_agent" else multi, question["question"], agents)
                except Exception as exc:
                    print(f"\nStopped at {key}: {str(exc)[:300]}\nRun the same command again later to continue.")
                    return
                results[key] = output | {"date": datetime.now().isoformat(timespec="seconds")}
                save()
                # The pause is outside the measured time
                time.sleep(max(0, len(output["usage"]) * SECONDS_PER_CALL - output["seconds"]))

            # A slow judge must not block the answers: after 2 failures in a row, grading waits for the next run
            if not is_graded(results[key]) and judge_failures < 2:
                try:
                    results[key]["grade"] = grade(question, results[key]["answer"], results[key]["sources"])
                    save()
                    judge_failures = 0
                    time.sleep(SECONDS_PER_CALL)  # the judge also has a limit per minute
                except Exception as exc:
                    judge_failures += 1
                    time.sleep(12 * SECONDS_PER_CALL)  # one minute, so that this limit is reset
                    print(f"  The judge did not answer for {key}: {str(exc)[:150]}")
            r = results[key]
            verdict = r["grade"]["accuracy"] if is_graded(r) else "to grade later"
            print(f"{label} | {question['id']} | {verdict} | {r['seconds']} s | {len(r['usage'])} calls", flush=True)

    waiting = sum(not is_graded(r) for r in results.values())
    if waiting:
        print(f"\nAll the answers are saved, but {waiting} are not graded yet. Run the same command again later.")
        return
    print(f"\nDone. Now run: python -m evaluation.report")


if __name__ == "__main__":
    main()
