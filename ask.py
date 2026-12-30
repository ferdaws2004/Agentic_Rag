"""Talk with the assistant in the terminal.

python ask.py                   conversation with memory ("new" = new conversation, "quit" = stop)
python ask.py "your question"   one single question
"""
import sys
import uuid

from agentic.assistant import Assistant


def show(result: dict) -> None:
    print("\n--- TRACE ---")
    for event in result["trace"]:
        details = ", ".join(f"{key}={value}" for key, value in event.items() if key != "step" and value not in ("", [], None))
        print(f"* {event['step']}: {details}")

    print("\n--- ANSWER ---")
    print(result["answer"] or f"ERROR: {result.get('error')}")
    if result.get("warning"):
        print("WARNING:", result["warning"])

    print("\n--- SOURCES ---")
    for i, item in enumerate(result["sources"], start=1):
        if f"[{i}]" in result["answer"]:
            print(f"[{i}] {item['agent']}: {item['source']} {item['url'] or ''}")

    usage = result["usage"]
    print(f"\n{len(usage)} LLM calls, {sum(u['input_tokens'] for u in usage)} input tokens, "
          f"{sum(u['output_tokens'] for u in usage)} output tokens, {result['seconds']} seconds")


assistant = Assistant()
conversation = str(uuid.uuid4())

if len(sys.argv) > 1:
    show(assistant.ask(" ".join(sys.argv[1:]), conversation))
else:
    while (question := input("\nYou: ").strip()) != "quit":
        if question == "new":
            conversation = str(uuid.uuid4())
            print("(new conversation)")
        else:
            show(assistant.ask(question, conversation))
