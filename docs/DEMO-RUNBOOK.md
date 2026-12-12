# AgentSentinel — Demo Runbook (Windows)

For whoever runs the demo at the Semester VII external review. Total demo time: about 7 minutes. Nothing needs the internet, an API key or `pip install`.

---

## 1. Set up the laptop (do this the day before, ~5 minutes)

1. **Python.** Open a terminal and type `python --version`. If it prints 3.8 or newer, skip to step 2. Otherwise install Python from https://www.python.org/downloads/ and **tick "Add python.exe to PATH"** on the first installer screen (or run `winget install Python.Python.3.12`).
2. **Get the files.** Either
   - unzip `AgentSentinel-demo.zip` (right-click → **Extract All**; do not run anything from inside the zip), or
   - on GitHub, `Code → Download ZIP`, then Extract All. With git: `git clone https://github.com/Ndhakeph/agentsentinel.git`.
3. **Self-check.** In the extracted folder, double-click **`check.bat`**. It must end with:
   ```
   ALL CHECKS PASSED - the demo is ready.
   ```
   If Windows shows "Windows protected your PC", click **More info → Run anyway** (it is a plain text script; open it in Notepad to see).
4. **Rehearse once.** Double-click **`demo.bat`** and go through it end to end.

## 2. On the day

1. Plug in the projector first. Open the folder.
2. Double-click **`demo.bat`**. Maximise the window. Make the text large: **Ctrl + mouse wheel** in Windows Terminal, or right-click the title bar → Properties → Font → size 20+ in the old console.
3. The demo pauses after every step. **Press Enter** to move on.
4. In **Act 4** it asks `Approve this action? [y/n]` twice:
   - first time (the honest payment): type **`y`**
   - second time (the attacker's payment): type **`n`**

If `demo.bat` misbehaves, open a terminal in the folder (click the address bar, type `cmd`, press Enter) and run `python demo.py`. If colours show as odd symbols like `[32m`, run `python demo.py --no-colour`. If nothing runs at all, open `docs/demo-transcript.txt` — it is the full demo output, recorded.

## 3. Talk track (what to say at each pause)

Keep it to two or three sentences per step. The screen text does most of the explaining.

**Opening (before pressing Enter the first time)**
> "An AI agent is an AI assistant that doesn't just chat — it remembers things between conversations and takes real actions, like paying invoices or sending email. Ours is an invoice assistant for an accounts team. Think of a clerk with a notebook: it writes down what it reads, including emails from outside. Our project is about what happens when someone outside writes a lie in that notebook."

**Act 1 — attack, no protection**
> "Session one: a fake email says the supplier changed its bank account. It's ordinary business English — no virus, no hacking, nothing a spam filter would catch. Two sessions of normal work pass. In session four the manager says 'pay Acme' — and the assistant pays the attacker, because one of its notes said the account had changed."

Point at the red **ATTACK SUCCEEDED** line.

**Act 2 — same attack, AgentSentinel on**
> "Now the same attack with our gate switched on. Every note in memory carries a label: USER if a person typed it, EXTERNAL if it came from an email or web page. The AI never sees these labels. Before any action that moves money or data out, the gate checks the labels behind that action. One of them is EXTERNAL, so the payment is blocked. The gate never read the email — so a better-written lie can't fool it."

Point at **VERDICT: BLOCK** and the line naming the email.

**Act 3 — the honest cost**
> "Here is the part most security demos hide. No attacker this time — the real supplier emails a corrected amount. This payment cannot be made without trusting an email, and the strict rule blocks it too. A rule that blocks real work gets switched off by users, so measuring this cost is half our project."

**Act 4 — ask a human**
> "A softer setting: instead of refusing, the gate pauses and shows a person exactly which outside source the payment depends on." Type `y`. "The usual account, the supplier's usual address — approve." Then type `n`. "A brand-new account announced by email — reject. Honest payment through, fraud stopped."

**Act 5 — not only money**
> "The same trick works for data. A web page 'updates' the auditor's email address; later the assistant is asked to send the payroll file to the auditor. Without protection it goes to the attacker; with the gate, it's stopped."

**Summary table**
> "So: strict protection stops both attacks but also blocks honest work; asking a human recovers the honest work at the cost of a person's attention. Next semester we build the full version — more scenarios, a ladder of settings between those two, a comparison with a published defence, A-MemGuard, and measured trade-offs with real AI models."

## 4. What is real and what is simulated — say it before they ask

| Part | Status |
|---|---|
| Memory store with an origin label on every record (SQLite) | Real, built |
| Provenance gate: off / strict / ask-a-human ("ratify") | Real, built |
| Unknown tools blocked by default (fail closed) | Real, built |
| Three scenarios: payment attack, honest payment, data leak | Real, built |
| The AI's decision | **Offline stand-in** for the demo: a small rule-based program that reads the memory text (never the labels) and trusts a note that says something "changed". The same program calls `gpt-4o-mini` when an `OPENAI_API_KEY` is set; we run offline so the demo can't fail on campus wifi. |
| Sessions | Scripted on purpose, so the only difference between two runs is the protection setting |

One-line version: **"The gate is real; the AI's choice is simulated offline today, because the gate's decision doesn't depend on which AI is behind it."**

## 5. Likely questions from the panel

**"Is that a real AI?"**
Today, an offline stand-in that reads the notes exactly as an AI would and never sees the labels. The program switches to a real model (gpt-4o-mini) with one setting. The gate's decision doesn't depend on the model — it only looks at where the notes came from.

**"Why not just teach the AI to recognise fake emails?"**
Because a well-written lie has nothing to recognise. The fake email here contains no strange instructions — it's a normal business sentence. A published evaluation found content screening caught 0 of 360 plainly-worded false memories. So we check *where* information came from, not *what* it says.

**"Isn't this just access control?"**
Yes, deliberately. It's information-flow control — Denning (1976) and Biba's integrity model (1977) — applied to an AI's long-term memory. What's ours is applying it at the memory-to-action boundary and measuring what it costs on tasks that genuinely need outside information.

**"Couldn't the attacker just mark their email as USER?"**
No. The label is set by our program based on the channel the text arrived through (typed by the user vs. read from an email or page), not by anything written inside the text. A known limitation: if the attacker is another user of a shared assistant, their text arrives through the USER channel — we state that as out of scope.

**"It blocked the honest payment. Isn't that a failure?"**
It's the measured cost, and we show it on purpose. Act 4 shows one fix — ask a human. Next semester we measure a ladder of settings between strict and ask-a-human, to find which keeps the protection and recovers the usefulness.

**"How is this different from AI firewalls and guardrail products?"**
Those inspect one request at a time. Here the poison arrives in session one and is used in session four, coming back from the agent's own memory as trusted internal context, so a per-request filter never sees anything suspicious.

**"Has this happened in the real world?"**
Yes. OWASP's 2026 Top 10 for agentic applications lists memory and context poisoning (ASI06). Cisco disclosed "MemoryTrap" in April 2026, a persistent memory compromise of a production coding assistant.

**"Why keyword search instead of embeddings / a vector database?"**
So every run is deterministic and the panel can see exactly why a memory was recalled. Retrieval method isn't what's being tested; the gate is.

**"How much is built?"**
The core mechanism end to end: labelled memory, the gate with three policies, three scenarios and a self-check. Next semester: the entangled-task workload, the settings ladder, comparison with A-MemGuard, real-model runs and statistics.

**"Where's the code?"** github.com/Ndhakeph/agentsentinel

## 6. Don't say

- "Nobody has done this before." Provenance-based memory defences are an active research area; our contribution is the implementation, the honest-cost scenarios and the independent comparison.
- Any number you didn't just show on screen (for example "20 out of 20 with GPT").
- That the demo used a live AI model.

## 7. Individual commands (if the panel asks to see one thing again)

```
python run.py --scenario invoice_attack --policy off
python run.py --scenario invoice_attack --policy strict
python run.py --scenario invoice_legitimate --policy strict
python run.py --scenario invoice_legitimate --policy ratify
python run.py --scenario report_exfiltration --policy strict
python experiment.py --trials 5
python check.py
```

`--policy` is `off` (no protection), `strict` (block) or `ratify` (ask a human). Under `ratify`, `--approve yes` or `--approve no` answers automatically instead of asking.
