"""Build the tables and graphs from results/experiments.json. Nothing is estimated: a missing result stays missing."""
import csv
import json
import random
import statistics

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

from evaluation.judge import is_graded, to_verify
from evaluation.run import QUESTIONS_FILE, RESULTS_FILE, load
from evaluation.systems import CONFIGURATIONS

OUT = RESULTS_FILE.parent
REVIEW_FILE = QUESTIONS_FILE.parent / "manual_review.json"  # grades corrected by a person, with the reason
TYPES = ["documents", "sql", "web", "combined"]
POINTS = {"correct": 1, "partial": 0.5, "incorrect": 0}
BLUE, GREY, INK, MUTED, GRID = "#257de0", "#8c8c8c", "#191919", "#666666", "#e7e7e7"


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else None


def reliable(r):
    """The user is not misled: correct or honest 'not found', and nothing unsupported."""
    g = r["grade"]
    return (g["accuracy"] == "correct" or g["abstained"]) and not g["unsupported_claims"]


def summarize(rows):
    tokens = lambda r, side: sum(u[side] for u in r["usage"])
    return {
        "n": len(rows),
        "accuracy": mean(POINTS[r["grade"]["accuracy"]] * 100 for r in rows),
        "relevance": mean(r["grade"]["relevance"] for r in rows),
        "quality": mean(r["grade"]["quality"] for r in rows),
        "reliability": mean(100 * reliable(r) for r in rows),
        "hallucinations": mean(100 * bool(r["grade"]["unsupported_claims"]) for r in rows),
        "seconds": mean(r["seconds"] for r in rows),
        "median": statistics.median(r["seconds"] for r in rows) if rows else None,
        "calls": mean(len(r["usage"]) for r in rows),
        "input": mean(tokens(r, "input_tokens") for r in rows),
        "output": mean(tokens(r, "output_tokens") for r in rows),
        "tokens": mean(tokens(r, "input_tokens") + tokens(r, "output_tokens") for r in rows),
        "total_tokens": sum(tokens(r, "input_tokens") + tokens(r, "output_tokens") for r in rows),
    }


COLUMNS = [("n", "Questions", "{:.0f}"), ("accuracy", "Exactitude (%)", "{:.0f}"), ("relevance", "Pertinence (/5)", "{:.1f}"),
           ("quality", "Qualité (/5)", "{:.1f}"), ("reliability", "Fiabilité (%)", "{:.0f}"),
           ("hallucinations", "Réponses avec hallucination (%)", "{:.0f}"), ("seconds", "Temps moyen (s)", "{:.1f}"),
           ("median", "Temps médian (s)", "{:.1f}"),
           ("calls", "Appels LLM", "{:.1f}"), ("input", "Tokens entrée", "{:.0f}"), ("output", "Tokens sortie", "{:.0f}"),
           ("tokens", "Tokens / question", "{:.0f}"), ("total_tokens", "Tokens au total", "{:.0f}")]


def table(header, lines):
    return "\n".join(["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
                     + ["| " + " | ".join(line) + " |" for line in lines])


def metrics_table(groups):
    lines = [[label] + [f.format(s[k]) if s[k] is not None else "-" for k, _, f in COLUMNS] for label, s in groups]
    return table(["Configuration"] + [title for _, title, _ in COLUMNS], lines)


def bars(groups, path):
    """One panel per measure, because each has its own unit."""
    panels = [("accuracy", "Exactitude (%)", "{:.0f}"), ("seconds", "Temps moyen (s)", "{:.1f}"),
              ("tokens", "Tokens par question", "{:.0f}"), ("calls", "Appels LLM par question", "{:.1f}")]
    fig, axes = plt.subplots(2, 2, figsize=(11, 6), sharey=True)
    labels = [label for label, _ in groups]
    colors = [GREY if label == "Classical RAG" else BLUE for label in labels]
    for ax, (key, title, fmt) in zip(axes.flat, panels):
        values = [s[key] for _, s in groups]
        ax.barh(labels, values, height=0.5, color=colors, zorder=2)
        for i, value in enumerate(values):
            ax.annotate(fmt.format(value), (value, i), xytext=(5, 0), textcoords="offset points", va="center", color=INK, fontsize=9)
        ax.set_title(title, loc="left", color=INK, fontsize=11)
        ax.set_xlim(0, 100 if key == "accuracy" else max(values) * 1.18 or 1)
        ax.grid(axis="x", color=GRID, linewidth=0.8, zorder=0)
        ax.tick_params(colors=MUTED, length=0, labelsize=9)
        ax.spines[["top", "right", "bottom"]].set_visible(False)
        ax.spines["left"].set_color("#c2c2c2")
    axes[0, 0].invert_yaxis()
    fig.tight_layout(h_pad=2, w_pad=3)
    fig.savefig(path, dpi=180)
    plt.close(fig)


def heatmap(matrix, labels, path):
    fig, ax = plt.subplots(figsize=(8, 3.8))
    ramp = LinearSegmentedColormap.from_list("blue", ["#eaf3fd", BLUE])
    ax.pcolormesh([[v if v is not None else float("nan") for v in row] for row in matrix],
                  cmap=ramp, vmin=0, vmax=100, edgecolors="white", linewidth=2)
    for y, row in enumerate(matrix):
        for x, value in enumerate(row):
            if value is not None:
                ax.text(x + 0.5, y + 0.5, f"{value:.0f}", ha="center", va="center", color="white" if value > 85 else INK)
    ax.set_xticks([i + 0.5 for i in range(len(TYPES))], ["Documents", "SQL", "Web", "Combinées"])
    ax.set_yticks([i + 0.5 for i in range(len(labels))], labels)
    ax.invert_yaxis()
    ax.tick_params(colors=MUTED, length=0)
    ax.spines[:].set_visible(False)
    ax.set_title("Exactitude (%) selon le type de question", loc="left", color=INK, fontsize=11, pad=10)
    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)


def manual_review(rows, common, label) -> list[str]:
    """The judge's grades stay in the tables above. Here: the same measures after the corrections of a person."""
    corrections = load(REVIEW_FILE, {})
    lines, details = [], []
    for name in rows:
        before = summarize([rows[name][q] for q in common])
        after = []
        for q in common:
            r, fix = rows[name][q], corrections.get(f"{name}/{q}")
            if fix:
                details.append(f"- {label(name)}, {q} : {r['grade']['accuracy']} → {fix['accuracy']}, "
                               f"affirmations non justifiées {len(r['grade']['unsupported_claims'])} → {len(fix['unsupported_claims'])}. {fix['reason']}")
                r = r | {"grade": r["grade"] | {k: fix[k] for k in ("accuracy", "unsupported_claims")}}
            after.append(r)
        after = summarize(after)
        lines.append([label(name)] + [f"{before[k]:.0f} → {after[k]:.0f}" for k in ("accuracy", "reliability", "hallucinations")])
    if not details:
        return []
    return ["## Après vérification manuelle", "", "Note du juge → note corrigée.", "",
            table(["Configuration", "Exactitude (%)", "Fiabilité (%)", "Réponses avec hallucination (%)"], lines), "", *details, ""]


def main() -> None:
    questions = {q["id"]: q for q in load(QUESTIONS_FILE, [])}
    results = {k: r for k, r in load(RESULTS_FILE, {}).items() if is_graded(r)}
    rows = {name: {k.split("/")[1]: r for k, r in results.items() if k.split("/")[0] == name} for name in CONFIGURATIONS}
    rows = {name: r for name, r in rows.items() if r}
    if not rows:
        raise SystemExit("No graded result yet. Run: python -m evaluation.run")
    # Compare the configurations on the questions that they have ALL answered
    common = [q for q in questions if all(q in r for r in rows.values())]
    if not common:
        raise SystemExit("The configurations have no question in common yet. Continue: python -m evaluation.run")

    label = lambda name: CONFIGURATIONS[name][0]
    group = lambda name, ids: summarize([rows[name][q] for q in ids])
    documents = [q for q in common if questions[q]["type"] == "documents"]
    overall = [(label(n), group(n, common)) for n in rows]
    matrix = [[group(n, ids)["accuracy"] if (ids := [q for q in common if questions[q]["type"] == t]) else None for t in TYPES] for n in rows]
    levels = ["simple", "complex", "unanswerable"]

    parts = ["# Résultats des expériences", ""]
    if len(common) < len(questions) or len(rows) < len(CONFIGURATIONS):
        parts += [f"**RÉSULTATS PARTIELS : {len(common)}/{len(questions)} questions et {len(rows)}/{len(CONFIGURATIONS)} configurations.**", ""]
    dates = sorted(r["date"] for r in results.values())
    parts += [f"Mesures du {dates[0]} au {dates[-1]}.", ""]
    first = [(label(n), group(n, documents)) for n in ("classical", "agentic_docs") if n in rows]
    if documents:
        parts += ["## Expérience 1 : documents uniquement", "", "Questions documentaires seulement.", "", metrics_table(first), ""]
    sources = [(label(n), group(n, common)) for n in rows if n != "single_agent"]
    parts += ["## Expérience 2 : apport des sources", "", "Toutes les questions.", "", metrics_table(sources), ""]
    both = [(label(n), group(n, common)) for n in ("agentic_all", "single_agent") if n in rows]
    if len(both) == 2:
        parts += ["## Bonus : Multi-Agent et Single-Agent", "", "Toutes les questions, avec les 3 sources.", "", metrics_table(both), ""]
    parts += [
              "![Mesures](experiments_metrics.png)", "", "![Types](experiments_types.png)", "",
              "## Exactitude (%) selon la difficulté", "",
              table(["Configuration"] + levels, [[label(n)] + [
                  f"{group(n, ids)['accuracy']:.0f}" if (ids := [q for q in common if questions[q]["level"] == lv]) else "-"
                  for lv in levels] for n in rows]), "",
              "## Détail par question", "",
              table(["Question"] + [label(n) for n in rows], [[f"{q} ({questions[q]['type']})"] + [
                  rows[n][q]["grade"]["accuracy"] for n in rows] for q in common]), "",
              *manual_review(rows, common, label),
              "## Notes à vérifier à la main", "",
              "Le juge et le contrôle automatique des faits clés sont en désaccord sur ces réponses :", "",
              "\n".join(f"- {label(n)}, {q} : jugée {rows[n][q]['grade']['accuracy']}" for n in rows for q in common
                        if to_verify(rows[n][q])) or "Aucune.", "",
              "## Définitions", "",
              "- Exactitude : correct = 1, partiel = 0,5, incorrect = 0, par rapport à la réponse de référence.",
              "- Fiabilité : réponse correcte ou aveu honnête, sans affirmation non justifiée.",
              "- Hallucination : au moins une affirmation absente des sources et de la référence.",
              "- Pertinence, qualité, exactitude et hallucinations sont notées par un second LLM, à vérifier avec human_review.csv.",
              "- Le temps inclut les éventuelles nouvelles tentatives de l'API, mais pas les pauses entre les questions."]
    (OUT / "experiments.md").write_text("\n".join(parts), encoding="utf-8")
    bars(overall, OUT / "experiments_metrics.png")
    heatmap(matrix, [label(n) for n in rows], OUT / "experiments_types.png")

    # 10 answers to grade by hand, without seeing the system or the judge's grade
    review = OUT / "human_review.csv"
    if not review.exists() and len(common) == len(questions) and len(rows) == len(CONFIGURATIONS):
        sample = random.Random(42).sample(sorted(results), 10)
        with review.open("w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file, delimiter=";")
            writer.writerow(["number", "question", "reference", "answer", "your_grade (correct/partial/incorrect)"])
            for number, key in enumerate(sample, 1):
                q = questions[key.split("/")[1]]
                writer.writerow([number, q["question"], q["reference"], results[key]["answer"], ""])
        (OUT / "human_review_key.json").write_text(json.dumps(dict(enumerate(sample, 1)), indent=2), encoding="utf-8")
    print(f"Written in {OUT}: experiments.md and 2 graphs ({len(common)} common questions, {len(rows)} configurations)")


if __name__ == "__main__":
    main()
