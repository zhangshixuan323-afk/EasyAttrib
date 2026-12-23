# Baselines and benchmarks

Use the `--method` and `--dataset` names below with `easyattrib experiment new`.
Paper titles link to the paper; repository links point to the authors' code.
The tables describe what EasyAttrib implements, not a reproduction of published scores.

## Baselines

| Baseline | `--method` | Paper | Venue / status | Original code |
| --- | --- | --- | --- | --- |
| Random | `random` | Built-in random control | Not applicable | Implemented in EasyAttrib |
| CORRECT | `correct` | [Condensed Error Recognition via Knowledge Transfer in Multi-agent Systems](https://arxiv.org/abs/2509.24088) | Who&When only | [UIUC-MLSys/CORRECT](https://github.com/UIUC-MLSys/CORRECT) |
| All-at-Once | `all_at_once` | [Which Agent Causes Task Failures and When?][ww-paper] | ICML 2025 Spotlight | [Who&When][ww-code] |
| Step-by-Step | `step_by_step` | [Which Agent Causes Task Failures and When?][ww-paper] | ICML 2025 Spotlight | [Who&When][ww-code] |
| Binary Search | `binary_search` | [Which Agent Causes Task Failures and When?][ww-paper] | ICML 2025 Spotlight | [Who&When][ww-code] |
| A2P | `a2p` | [Abduct, Act, Predict: Scaffolding Causal Inference for Automated Failure Attribution in Multi-Agent Systems](https://arxiv.org/abs/2509.10401) | arXiv preprint (2025) | [ResearAI/A2P](https://github.com/ResearAI/A2P) |
| ECHO | `echo` | [Where Did It All Go Wrong? A Hierarchical Look into Multi-Agent Error Attribution](https://arxiv.org/abs/2510.04886) | [NeurIPS 2025 Workshop on Evaluating the Evolving LLM Lifecycle][echo-venue] | No verified repo; [appendix code](https://arxiv.org/html/2510.04886v2) |
| FALAT | `falat` | [FALAT: Tracing Failures in LLM Agent Trajectories via Dependency-Guided Search](https://arxiv.org/abs/2606.00765) | arXiv preprint (2026) | No verified repo |

Random samples the agent and step independently. The three Who&When methods and
A2P adapt [upstream prompts](api-reference.md#research-sources). EasyAttrib
reconstructs ECHO from its appendix and [FALAT](baselines-falat.md) from its paper.

## Benchmarks

| Benchmark | `--dataset` | Paper | Venue / status | Original code | Data used by EasyAttrib |
| --- | --- | --- | --- | --- | --- |
| Who&When | `whowhen` | [Which Agent Causes Task Failures and When? On Automated Failure Attribution of LLM Multi-Agent Systems][ww-paper] | ICML 2025 Spotlight | [Who&When][ww-code] | [184 traces](https://huggingface.co/datasets/Kevin355/Who_and_When) |
| TracerTraj | `tracertraj` | [AgenTracer: Who Is Inducing Failure in the LLM Agentic Systems?](https://arxiv.org/abs/2509.03312) | [ICLR 2026 Poster](https://iclr.cc/virtual/2026/poster/10007726) | [AgenTracer](https://github.com/bingreeky/AgenTracer) | [790 test cases](https://github.com/bingreeky/AgenTracer/releases/tag/data-v1.0.0) from the expanded release |
| TraceElephant | `traceelephant` | [Seeing the Whole Elephant: A Benchmark for Failure Attribution in LLM-based Multi-Agent Systems](https://aclanthology.org/2026.acl-long.912/) | ACL 2026 Long Paper | [TraceElephant](https://github.com/TraceElephant/TraceElephant) | [147 text cases](https://huggingface.co/datasets/TraceElephant/TraceElephant); 73 multimodal cases excluded |
| Who&When Pro | `whowhen_pro` | [Who&When Pro: Can LLMs Really Attribute Failures in AI Agents?](https://arxiv.org/abs/2607.09996) | [NeurIPS 2026, Evaluations & Datasets Track](https://leoljl.github.io/) | [ag2ai/whowhen_pro](https://github.com/ag2ai/whowhen_pro) | [6,257 text cases](https://huggingface.co/datasets/Leoxx/whowhen_pro) across eight frameworks |

**Comparing results.** The [TracerTraj release differs from the paper dataset][tracer-release].
For [Who&When Pro](whowhen-pro.md), EasyAttrib averages Who and When scores over
individual text cases. The official leaderboard averages across frameworks and
also evaluates error modes.

Publication and repository links checked on 2026-12-21. A preprint label means
we could verify the manuscript but not a conference or journal acceptance.

[ww-paper]: https://proceedings.mlr.press/v267/zhang25cq.html
[ww-code]: https://github.com/ag2ai/Agents_Failure_Attribution
[echo-venue]: https://www.amazon.science/publications/where-did-it-all-go-wrong-a-hierarchical-look-into-multi-agent-error-attribution
[tracer-release]: https://github.com/bingreeky/AgenTracer/issues/8
