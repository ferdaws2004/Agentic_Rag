# Résultats des expériences

Mesures du 2026-12-30T17:37:24 au 2026-12-31T09:30:32.

## Expérience 1 : documents uniquement

Questions documentaires seulement.

| Configuration | Questions | Exactitude (%) | Pertinence (/5) | Qualité (/5) | Fiabilité (%) | Réponses avec hallucination (%) | Temps moyen (s) | Temps médian (s) | Appels LLM | Tokens entrée | Tokens sortie | Tokens / question | Tokens au total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Classical RAG | 7 | 100 | 5.0 | 5.0 | 100 | 0 | 6.8 | 5.1 | 1.0 | 929 | 42 | 971 | 6797 |
| Agentic: documents | 7 | 100 | 5.0 | 5.0 | 100 | 0 | 15.1 | 15.9 | 4.7 | 2850 | 283 | 3132 | 21927 |

## Expérience 2 : apport des sources

Toutes les questions.

| Configuration | Questions | Exactitude (%) | Pertinence (/5) | Qualité (/5) | Fiabilité (%) | Réponses avec hallucination (%) | Temps moyen (s) | Temps médian (s) | Appels LLM | Tokens entrée | Tokens sortie | Tokens / question | Tokens au total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Classical RAG | 15 | 50 | 3.9 | 3.9 | 93 | 0 | 6.4 | 3.7 | 1.0 | 924 | 28 | 952 | 14279 |
| Agentic: documents | 15 | 57 | 3.5 | 3.7 | 73 | 0 | 14.5 | 13.0 | 4.5 | 2740 | 325 | 3066 | 45988 |
| Agentic: documents + SQL | 15 | 83 | 4.7 | 4.3 | 73 | 27 | 14.4 | 14.6 | 5.3 | 2849 | 308 | 3157 | 47358 |
| Agentic: documents + web | 15 | 80 | 4.3 | 4.3 | 87 | 0 | 13.7 | 9.9 | 5.5 | 6459 | 468 | 6927 | 103899 |
| Agentic: 3 sources | 15 | 93 | 5.0 | 4.9 | 87 | 13 | 17.2 | 17.9 | 5.6 | 5092 | 370 | 5462 | 81930 |

## Bonus : Multi-Agent et Single-Agent

Toutes les questions, avec les 3 sources.

| Configuration | Questions | Exactitude (%) | Pertinence (/5) | Qualité (/5) | Fiabilité (%) | Réponses avec hallucination (%) | Temps moyen (s) | Temps médian (s) | Appels LLM | Tokens entrée | Tokens sortie | Tokens / question | Tokens au total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Agentic: 3 sources | 15 | 93 | 5.0 | 4.9 | 87 | 13 | 17.2 | 17.9 | 5.6 | 5092 | 370 | 5462 | 81930 |
| Single-Agent: 3 sources | 15 | 100 | 4.7 | 4.6 | 73 | 27 | 6.9 | 3.8 | 2.4 | 3902 | 115 | 4017 | 60261 |

![Mesures](experiments_metrics.png)

![Types](experiments_types.png)

## Exactitude (%) selon la difficulté

| Configuration | simple | complex | unanswerable |
|---|---|---|---|
| Classical RAG | 57 | 36 | 100 |
| Agentic: documents | 57 | 50 | 100 |
| Agentic: documents + SQL | 79 | 100 | 0 |
| Agentic: documents + web | 86 | 71 | 100 |
| Agentic: 3 sources | 93 | 93 | 100 |
| Single-Agent: 3 sources | 100 | 100 | 100 |

## Détail par question

| Question | Classical RAG | Agentic: documents | Agentic: documents + SQL | Agentic: documents + web | Agentic: 3 sources | Single-Agent: 3 sources |
|---|---|---|---|---|---|---|
| Q01 (documents) | correct | correct | correct | correct | correct | correct |
| Q02 (documents) | correct | correct | incorrect | correct | correct | correct |
| Q03 (documents) | correct | correct | correct | correct | correct | correct |
| Q04 (documents) | correct | correct | correct | correct | correct | correct |
| Q05 (documents) | correct | correct | correct | correct | correct | correct |
| Q06 (documents) | correct | correct | correct | correct | correct | correct |
| Q07 (documents) | correct | correct | incorrect | correct | correct | correct |
| Q08 (sql) | incorrect | incorrect | correct | incorrect | correct | correct |
| Q09 (sql) | incorrect | incorrect | correct | incorrect | correct | correct |
| Q10 (sql) | incorrect | incorrect | correct | partial | partial | correct |
| Q11 (web) | incorrect | incorrect | correct | correct | partial | correct |
| Q12 (web) | incorrect | incorrect | partial | correct | correct | correct |
| Q13 (combined) | partial | partial | correct | partial | correct | correct |
| Q14 (combined) | incorrect | partial | correct | correct | correct | correct |
| Q15 (combined) | incorrect | partial | correct | correct | correct | correct |

## Après vérification manuelle

Note du juge → note corrigée.

| Configuration | Exactitude (%) | Fiabilité (%) | Réponses avec hallucination (%) |
|---|---|---|---|
| Classical RAG | 50 → 50 | 93 → 93 | 0 → 0 |
| Agentic: documents | 57 → 57 | 73 → 73 | 0 → 0 |
| Agentic: documents + SQL | 83 → 83 | 73 → 87 | 27 → 7 |
| Agentic: documents + web | 80 → 77 | 87 → 80 | 0 → 0 |
| Agentic: 3 sources | 93 → 97 | 87 → 93 | 13 → 7 |
| Single-Agent: 3 sources | 100 → 100 | 73 → 87 | 27 → 13 |

- Agentic: documents + SQL, Q10 : correct → correct, affirmations non justifiées 1 → 0. Le juge a pris un numéro de citation pour une affirmation.
- Agentic: documents + SQL, Q11 : correct → correct, affirmations non justifiées 1 → 0. Le juge a pris un numéro de citation pour une affirmation.
- Agentic: documents + SQL, Q12 : partial → partial, affirmations non justifiées 1 → 0. Dire que le mois manque dans les sources est honnête, ce n'est pas une hallucination.
- Agentic: documents + web, Q11 : correct → partial, affirmations non justifiées 0 → 0. Répond « 8, 9 ou 10 selon la source » sans conclure que 10 est le nombre actuel.
- Agentic: 3 sources, Q10 : partial → correct, affirmations non justifiées 1 → 0. Les 2 destinations et leurs régions sont justes. La question ne demandait pas les années. La même réponse a été jugée correcte pour « documents + SQL ».
- Agentic: 3 sources, Q11 : partial → partial, affirmations non justifiées 2 → 1. Le nombre 10 est juste, mais Sfax n'est pas un site inscrit. Une seule des deux affirmations signalées est dans la réponse.
- Single-Agent: 3 sources, Q08 : correct → correct, affirmations non justifiées 1 → 0. Le juge a pris un numéro de citation pour une affirmation.
- Single-Agent: 3 sources, Q10 : correct → correct, affirmations non justifiées 1 → 0. Le juge a pris un numéro de citation pour une affirmation.

## Notes à vérifier à la main

Le juge et le contrôle automatique des faits clés sont en désaccord sur ces réponses :

- Agentic: documents + web, Q10 : jugée partial
- Agentic: documents + web, Q13 : jugée partial
- Agentic: documents + web, Q15 : jugée correct
- Agentic: 3 sources, Q10 : jugée partial
- Agentic: 3 sources, Q11 : jugée partial

## Définitions

- Exactitude : correct = 1, partiel = 0,5, incorrect = 0, par rapport à la réponse de référence.
- Fiabilité : réponse correcte ou aveu honnête, sans affirmation non justifiée.
- Hallucination : au moins une affirmation absente des sources et de la référence.
- Pertinence, qualité, exactitude et hallucinations sont notées par un second LLM, à vérifier avec human_review.csv.
- Le temps inclut les éventuelles nouvelles tentatives de l'API, mais pas les pauses entre les questions.