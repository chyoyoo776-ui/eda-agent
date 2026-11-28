# EDA Agent product design

[English README](../README.md) · [中文说明](../README.zh-CN.md) · [Evaluation](../EVALUATION.md)

## The analyst's problem

Analysts who inherit an unfamiliar database have to find the relevant tables, check field coverage, and decide which questions the data can answer. EDA Agent helps with this first pass and keeps the evidence available for review.

| Analyst's starting point | What the agent does | What the analyst gets |
| --- | --- | --- |
| “I don't know what to investigate yet.” | Inspects the database and looks across relevant aspects of the data. | Candidate findings, follow-up directions, and a trace of the queries. |
| “I need to answer a specific question.” | Checks the available tables and fields against the goal. | A short result with SQL evidence, or a description of what's missing and one feasible next step. |

## Two design decisions

**Keep feasibility and analysis distinct.** Some questions require entities or fields the database never contained. If the agent can't calculate repurchase from weather data, it can explain the gap and suggest a separate weather analysis without spending more tool calls on it.

**Render reported metrics from the query output.** In the baseline flight example, SQL returned 15 carriers and the written report listed six. The goal-directed flow now renders the selected query rows and links to their SQL and result trace. The model still chooses the query and the business definitions, so analysts should review those choices.

## Success criteria

| Dimension | What to check |
| --- | --- |
| Coverage | The agent checks the relevant tables and fields, or explores several dimensions when no specific goal is given. |
| Finding quality | Supported outputs use the right units and denominators and can be checked against independent SQL. Unsupported outputs explain the data gap. |
| Exploration efficiency | Queries serve the task and the agent stops when it has answered the question or identified a blocker. |
| Explainability | A reader can trace a reported value to the query and the returned rows. |

[The published evaluation](../EVALUATION.md) covers three goal-directed cases, each run once per version. All three passed retesting. The [original design and usage notes (Chinese)](../evaluation/history/full-report-2026-11-28/README.md) and the [full-report evaluation](../evaluation/history/full-report-2026-11-28/EVALUATION.md) document broader exploration separately. The analyst decides which leads to investigate and which results are suitable for a business decision.
