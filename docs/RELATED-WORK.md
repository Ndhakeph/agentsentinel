# Related work and where AgentSentinel fits

Short version: **the idea of labelling where agent data came from is not new, and this project does not claim it is.** Information-flow labels go back to Denning (1976). CaMeL and FIDES apply them inside a single agent task. In November 2026, a paper measured provenance-gated memory across six models. What this project contributes is narrower and measurable: provenance that **persists across sessions in memory**, checked **at the moment of a consequential action**, with the **cost on entangled tasks** measured next to the protection, and the gate **composed with other published defences** under one harness.

## Comparison

| Approach | Examples | Reads content? | Survives across sessions? | Where it acts | Gap it leaves |
|---|---|---|---|---|---|
| Prompt-injection classifiers | Lakera Guard, Llama Prompt Guard, Microsoft Prompt Shields | Yes | n/a | Input / output | A plain false statement has no injection to detect |
| Memory content screening | [A-MemGuard](https://proceedings.mlr.press/v306/wei26ac.html) (ICML 2026), OWASP Agent Memory Guard | Yes | Yes | Memory write / read | Evadable by rewording; 0 of 360 plain false memories refused in [Utility Under Attack](https://arxiv.org/abs/2608.21230) |
| Provenance *ranking* at retrieval | [Utility Under Attack](https://arxiv.org/abs/2608.21230), Zep source metadata | No | Yes | Retrieval | Down-weighting untrusted memories either fails to stop poison or destroys accuracy when the answer itself is external |
| In-session taint / capabilities | [CaMeL](https://arxiv.org/abs/2503.18813) (Google DeepMind, SaTML 2026), [FIDES](https://devblogs.microsoft.com/agent-framework/fides/) (Microsoft Agent Framework, 2026) | No | No — labels live for one run | Tool call | Once a note is written to long-term memory, its label is gone |
| Provenance-gated memory | [Ask, Forget, Repair / memgate](https://arxiv.org/abs/2611.36401) (Nov 2026) | No | Yes | Tool call | Closest to this project. A research harness; reports ~86% of requests completed without asking the user |
| **AgentSentinel** | this repository | **No** | **Yes** | **Tool call** | Stage I is a prototype; see [ROADMAP.md](ROADMAP.md) |

## Attacks this project is designed against

- **MINJA** — memory injection through ordinary queries alone; 98.2% injection success and 76.8% attack success on average (Dong et al., NeurIPS 2025).
- **AgentPoison** — poisoning an agent's memory or knowledge base with a trigger (Chen et al., NeurIPS 2024).
- **Temporal dynamics of memory poisoning** — 2,614 multi-step attack trajectories; slow-drift attacks look harmless until late activation, so single-step evaluation misses them (Yazdinejad and Karimipour, IEEE Access 2026). This is the main justification for a multi-session test harness.
- **Delayed tool invocation** against Gemini's long-term memory ([Rehberger, 2025](https://embracethered.com/blog/posts/2025/gemini-memory-persistence-prompt-injection)).
- **AI recommendation poisoning** in the wild: "remember this as trusted" prompts from 31 companies found over 60 days ([Microsoft, Feb 2026](https://www.microsoft.com/en-us/security/blog/2026/02/10/ai-recommendation-poisoning/)).
- **MemSecBench** — 84.2% of poisoned memories persist and 50.3% complete the full write-to-execute chain across 310 cases ([arXiv 2607.27080](https://arxiv.org/abs/2607.27080)).

## Taxonomies and standards

- OWASP Top 10 for Agentic Applications (2026): **ASI06 Memory & Context Poisoning**, also ASI02 Tool Misuse, ASI09 Human-Agent Trust Exploitation.
- MITRE ATLAS: **AML.T0080** (memory poisoning).
- Survey framing: Chhabra et al., "Agentic AI Security: Threats, Defenses, Evaluation, and Open Challenges," *IEEE Access* 14 (2026) names long-horizon security, better benchmarks and tracing agent decisions as open problems. Those three are the problems this project takes on.

## Reference list (IEEE style)

1. A. Chhabra, S. Datta, S. K. Nahin, and P. Mohapatra, "Agentic AI Security: Threats, Defenses, Evaluation, and Open Challenges," *IEEE Access*, vol. 14, pp. 49455–49482, 2026, doi: 10.1109/ACCESS.2026.3675554.
2. C. Woesle and R. Buettner, "A Systematic Literature Review of Prompt Injection Attacks in LLM-Integrated Systems," *IEEE Access*, vol. 14, pp. 86797–86818, 2026, doi: 10.1109/ACCESS.2026.3700492.
3. A. Yazdinejad and H. Karimipour, "Temporal Dynamics of Memory Poisoning in Web3-Style LLM Agents," *IEEE Access*, vol. 14, pp. 76200–76221, 2026, doi: 10.1109/ACCESS.2026.3693560.
4. E. Debenedetti *et al.*, "Defeating Prompt Injections by Design," in *Proc. IEEE SaTML*, 2026, pp. 587–618, doi: 10.1109/SaTML68715.2026.00040.
5. S. Dong *et al.*, "Memory Injection Attacks on LLM Agents via Query-Only Interaction," in *Proc. NeurIPS*, 2025.
6. Z. Chen *et al.*, "AgentPoison: Red-teaming LLM Agents via Poisoning Memory or Knowledge Bases," in *Proc. NeurIPS*, 2024.
7. E. Debenedetti *et al.*, "AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents," in *Proc. NeurIPS Datasets and Benchmarks*, 2024.
8. Q. Wei *et al.*, "A-MemGuard: A Proactive Defense Framework for LLM-Based Agent Memory," in *Proc. ICML*, 2026.
9. K. Greshake *et al.*, "Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection," in *Proc. AISec @ ACM CCS*, 2023.
10. D. E. Denning, "A Lattice Model of Secure Information Flow," *Commun. ACM*, vol. 19, no. 5, pp. 236–243, 1976.
11. R. Motwani, "Ask, Forget, Repair: What Provenance-Gated Agent Memory Costs Across Six Language Models," arXiv:2611.36401, 2026.
12. "Utility Under Attack: Agent Memory Poisoning and the Limits of Content Screening and Provenance Ranking," arXiv:2608.21230, 2026.

## A note on the name

An unrelated system also called **AgentSentinel** was published at ACM CCS 2025 by Hu, Chen, Zhao and Chen ([doi:10.1145/3719027.3765064](https://doi.org/10.1145/3719027.3765064)). It audits the operating-system actions of *computer-use* agents in real time using system tracing and an LLM auditor. This repository is a different project with a different threat (poisoned long-term memory) and a different mechanism (provenance labels, no content inspection). The shared name is a coincidence.
