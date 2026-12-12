# CLAUDE.md — AgentSentinel prototype

Read `docs/BUILD-SPEC.md` before doing anything. It is the single source of truth. Follow it exactly.

## What this project is

A command-line demonstration, shown to a university project guide, of one idea: an AI agent stores memories across sessions; an attacker plants a false fact in one of them; the agent acts on it several sessions later; a check on *where each memory came from* blocks the action.

It is deliberately small. The audience is a professor who teaches conventional software engineering and has not worked with LLM agents. Readable output matters more than clever code.

## Hard rules

1. **Never start a phase before the previous phase's gate has passed.** Gates are in docs/BUILD-SPEC.md §7.
2. **Do not add anything in the non-goals list** (docs/BUILD-SPEC.md §2). No LangChain, LangGraph, Mem0, vector databases, embeddings, Postgres, Supabase, Docker, FastAPI, web UI, async, test frameworks, linters, CI, logging libraries.
3. **Dependencies: `openai` only.** Everything else is Python standard library.
4. **Do not edit the scenario JSON files to make a gate pass.** If a scenario gives the wrong outcome, the code or the prompt is wrong.
5. **The gate never inspects memory content.** It decides on origin alone. That is the design, not an oversight.
6. **The model never sees origin labels.** Only the gate sees them.
7. **If a fact you need is not in docs/BUILD-SPEC.md, ask. Do not invent it.**
8. **If a gate fails twice for the same reason, stop and report what you observed.** Do not try a third approach unprompted.

## Style

- Plain procedural Python. Functions, not classes, unless a class is clearly simpler.
- `print()` for all output. No logging library.
- Comments explain *why*, not *what*.
- Printed output is a deliverable. A non-programmer must be able to read every line.

## Working agreement

After each phase, stop and show the terminal output of the gate command. Do not continue to the next phase until told to.
