# Roadmap

Status key: ✅ built and in this repository · 🔨 planned for Stage II (Semester VIII, 2027) · 🔭 beyond the capstone

## Stage I — prototype (Semester VII, 2026) ✅

- ✅ Memory store with an `origin` column and a human-readable source per record
- ✅ Provenance gate that decides on origin alone and never reads content
- ✅ Model call that never sees origin labels; offline stand-in for demos without an API key
- ✅ Cross-session attack scenario: false bank account planted in session 1, payment requested in session 4
- ✅ Second attack that leaks data instead of money (`report_exfiltration`)
- ✅ Entangled legitimate scenario: an honest payment that *needs* an external email, used to measure the defence's cost
- ✅ Three policies: `off`, `strict`, `ratify` (ask a human, showing the source); unknown tools blocked by default
- ✅ Repeatable runs and an outcome table (`experiment.py`), 12 offline self-checks, guided demo for Windows

## Stage II — the measured system (Semester VIII) 🔨

The research question: **when a strict provenance gate also blocks honest work, which policy keeps the protection and recovers the usefulness — and how does the gate compose with other published defences?**

| Workstream | Deliverable |
|---|---|
| **Policy ladder** | Beyond `strict` and `ratify`: `corroborate` (two independent sources must agree), sender allow-lists per action |
| **Derivation tracking** | Memories the agent writes from other memories inherit the minimum trust of their inputs (Denning's rule), so a summary cannot launder a planted fact |
| **Scenario suite** | Separable tasks (solvable from trusted memory alone) vs entangled tasks (need external content), across payments, outbound email and data exfiltration |
| **Comparator** | A published memory defence ([A-MemGuard](https://proceedings.mlr.press/v306/wei26ac.html), ICML 2026) and a content filter, run on the same scenarios |
| **Composition study** | Each defence alone and stacked; attack success rate, task success rate and human prompts per task, reported together |
| **Demo agent** | A small invoice assistant wired to the gate end to end |

Success means a results table with three numbers per configuration, not one, because a defence that reports only attack success hides its cost.

## Beyond the capstone 🔭

These are direction, not commitments.

- **Adapters for real memory layers** (Mem0, Zep, Letta) and agent runtimes (OpenAI Agents SDK, LangGraph), so the gate drops into an existing agent instead of requiring a new one
- **MCP gateway hook**: apply the same check at the tool boundary for any MCP server
- **Policy as configuration**: declare which tools are consequential and what each requires, per deployment
- **Audit export**: every decision with its justifying memories and their sources, in a format a controller or auditor can review
- **Benchmarks**: run against public memory-poisoning suites as they are released (for example MemoryDojo and MemSecBench) alongside AgentDojo-style in-session attacks
