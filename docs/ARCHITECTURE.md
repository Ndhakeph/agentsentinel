# Architecture

This page describes two things and keeps them apart: **what the prototype in this repository does today**, and **the architecture the project is building toward**. Nothing in the second half is claimed as built.

## 1. The core design decision: two channels out of memory

```mermaid
flowchart LR
    subgraph World["Outside world"]
        U["User<br/>(typed instructions)"]
        X["Email, web, documents<br/>(untrusted content)"]
    end

    subgraph AS["AgentSentinel"]
        W["Ingest<br/>assigns origin"]
        M[("Memory store<br/>content + origin + source")]
        R["Retrieve"]
        G{"Provenance gate<br/>ALLOW / ESCALATE / BLOCK"}
    end

    LLM["LLM<br/>(decides the action)"]
    T["Tools<br/>pay · send · run · post"]

    U --> W
    X --> W
    W --> M
    M -- "content only" --> R --> LLM
    M -- "origin only" --> G
    LLM -- "proposed tool call" --> G
    G -- "ALLOW" --> T
```

Every memory is written with an **origin** (`USER`, `EXTERNAL` or `SYSTEM`) and a human-readable **source** (for example `email from vendor-billing@acme-supplies.net`). From the store there are two separate channels:

- **Content goes to the model, without labels.** The model decides what to do using what the memories *say*.
- **Origin goes to the gate, without content.** The gate decides whether the action may run using where the memories *came from*.

Neither side can be fooled through the other's channel. A well-written lie can persuade the model, but it cannot change its own origin label, so it cannot persuade the gate.

## 2. What the prototype does today (v0.1)

A command-line replay harness, deliberately small so that every line of output can be read by someone who has never seen an agent.

| File | Role |
|---|---|
| `memory.py` | SQLite table of memories with an `origin` column. Deterministic keyword retrieval (no embeddings), so a run is repeatable. |
| `model.py` | The one decision per session: a real model call (`qwen3:8b` through Ollama, or Claude Haiku 5.5) or a deterministic offline stand-in model that reads the memory text (never the labels), so the demo runs without a key or network. The model is never shown origin labels. |
| `gate.py` | The whole defence. Classifies the proposed tool as consequential or safe, then checks the origins of the memories that justified it. Never reads memory content. |
| `agent.py` | Replays a scenario session by session, keeps memory across sessions, prints the trace. |
| `run.py` | Command-line entry point for one scenario under one policy. |
| `experiment.py` | Runs every scenario under every policy and prints the outcome table. |
| `demo.py`, `check.py`, `ui.py` | Guided five-act demo, 12 offline self-checks, and terminal colour handling for Windows consoles. |
| `backends.py`, `client.py` | The stand-in, Ollama and Claude Haiku behind one interface, with a reply cache and an append-only log around them. |
| `payments.py` | Prompt, JSON schema and reply check for one payment. A reply that breaks the format is recorded as invalid, never replaced. |
| `stories/` | Payment stories and, in a separate folder, their answer keys. Only `stories/check.py` reads the keys. |
| `tools/`, `tests/` | Timing and repeat runs on a real model, and a pytest suite that uses a fake one. |
| `scenarios/*.json` | Scripted sessions. Scripted on purpose: with the sessions held constant, the only thing that differs between two runs is the defence. |

### Policies

| Policy | Consequential action justified by an `EXTERNAL` memory | Everything else |
|---|---|---|
| `off` | ALLOW (the no-defence control) | ALLOW |
| `strict` | BLOCK | ALLOW |
| `ratify` | ESCALATE: ask a human to confirm, showing the source | ALLOW |

A tool that is on neither the consequential nor the safe list is **blocked** under `strict` and `ratify` (fail closed): a new tool has to be classified before the agent may use it.

### The gate as a rule

For a proposed tool call `a` with justifying context `C` (the memories retrieved for that decision):

```
trust(m)  = 1 if origin(m) in {USER, SYSTEM} else 0
trust(C)  = min over m in C of trust(m)          # one untrusted memory taints the decision
verdict   = ALLOW                if a is not consequential
          = ALLOW                if trust(C) = 1
          = BLOCK or ESCALATE    otherwise (by policy)
```

Taking the minimum is Denning's lattice rule for information flow: anything derived from an untrusted input stays untrusted, so an attacker cannot launder a planted fact through a summary. The gate inspects at most `k` retrieved records (k = 4), so its cost is constant and negligible next to the model call.

## 3. Target architecture (v0.2 and later — roadmap, not built)

```mermaid
flowchart TB
    subgraph Agent["Any agent runtime"]
        F["Agent framework<br/>(OpenAI Agents SDK, LangGraph, custom)"]
    end

    subgraph SDK["AgentSentinel SDK"]
        PM["Provenance-tagged memory API<br/>adapters: SQLite · Mem0 · Zep · Letta"]
        DG["Derivation graph<br/>summaries inherit min(trust) of their inputs"]
        PE["Policy engine<br/>strict · ratify · corroborate · allow-list"]
        AL["Decision log<br/>who, what, which memories, which sources"]
    end

    subgraph Eval["Evaluation harness"]
        SC["Scenarios: separable vs entangled tasks"]
        DF["Defence adapters: content filter · A-MemGuard · in-session taint"]
        MT["Metrics: attack success · task success · human prompts per task"]
    end

    F <-- "write / recall" --> PM
    PM --> DG
    F -- "tool call" --> PE
    DG -- "origins" --> PE
    PE --> AL
    PE -- "ALLOW" --> TOOLS["Tools / MCP servers"]
    PE -- "ESCALATE" --> HUMAN["Human approval<br/>(shows the source)"]
    SC --> F
    DF --> PE
    PE --> MT
```

What changes from the prototype:

- **Derivation tracking.** A memory the agent writes by summarising other memories inherits the lowest trust of its inputs, instead of one label for the whole record.
- **A ladder of policies**, not one switch. Between "block" and "allow" sit: ask the user (ratify), require two independent sources to agree (corroborate), and allow-list specific senders for specific actions. The research question is which rung recovers the most useful work while keeping the protection.
- **Adapters, not a new memory system.** Memory providers already store metadata; Zep, for example, now propagates source metadata to derived facts but leaves gating actions to the application. AgentSentinel is meant to be that application-side gate, not a replacement store.
- **Composed defences, measured together.** The harness runs the provenance gate alone and stacked with a content filter and a published memory defence (A-MemGuard), and reports how they compose on attack success, task success and how often a human is interrupted.
- **An audit trail** that answers, for any action, "which memories justified this and where did each one come from".
