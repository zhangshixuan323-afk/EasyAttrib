# Method fidelity and implementation map

All methods implement the papers' inference designs. User-selected model and
generation settings are separate from the algorithms. No local historical
compression, candidate preselection or automatic format-repair LLM is inherited.

| Method | Paper design implemented | Local files |
| --- | --- | --- |
| random | Independent uniform actor and event draws; recorded seed. | `src/easyattrib/methods.py` |
| all-at-once | One full actor-prefixed trace; one attribution call; explicit zero-based step definition. | `methods.py` |
| step-by-step | Increasing complete prefixes; inspect latest action; stop at first Yes; abstain if none. | `methods.py` |
| binary search | Recursively select a half of the current interval; stop at one event and return its actor. | `methods.py` |
| A2P | Complete numbered trace; Abduction, Action, Prediction inside one inference pass; imagined 3–5-turn continuation. | `methods.py`, `a2p_prompt.py` |
| ECHO | Hierarchical contexts; 3 of 6 specialist analysts; separate agent/step phases; confidence-weighted consensus. | `plugins/echo/src/easyattrib_echo/` |

## Sources

- Who&When: [paper v2](https://arxiv.org/html/2505.00212v2),
  [published implementation](https://github.com/ag2ai/Agents_Failure_Attribution).
- A2P: [paper v2](https://arxiv.org/html/2509.10401v2),
  [prompt source at fixed commit](https://github.com/ResearAI/A2P/blob/7953d780c85054721a7b4bf246bcf60a16bb28af/Automated_FA/Lib/utils.py).
- ECHO: [paper v2 and appendix](https://arxiv.org/html/2510.04886v2),
  especially Sections 3–4 and Appendices A.1, A.3, A.5 and A.7.

## Explicit reconstruction choices

The Who&When binary-search pseudocode describes testing the first half, while
the released prompt asks which half of the current interval contains the error.
The current implementation follows that released prompt interface. Both shrink
the interval, but their presented evidence differs; this choice is versioned and
must be retained in reproduction reports. An ambiguous answer selects a seeded
random half as in the released implementation, and the decision is recorded.

The Who&When method prompts are readable reconstructions of the paper's requested
judgments and output protocols. A2P retains the upstream three-phase prompt text,
with protocol-controlled reference-answer insertion and public context for new
datasets. These are method reproductions, not claims of byte-identical author runs.
No full-trace method discards the middle or tail of the log.

ECHO defaults to `context_mode="expanded"`: build all positional hierarchical
views described by Algorithm 1. Each view retains full text at distance ≤1,
decisions at 2–3, summaries at 4–6, and milestones beyond 6. Regex extraction and
50/20/15-word limits follow Appendix A.3. This is the method's own compression,
not a common preprocessor. Expanded views can be large; the toolkit does not
silently replace them with another representation.

An explicit `Echo(context_mode="appendix")` reproduces A.5's alternate packaging:
the full turn catalog plus the first hierarchy example truncated to 1,000 characters.
The paper's appendix and prose do not completely specify one identical I4 prompt
assembly. The chosen mode is saved in method configuration. Phase prompts and
the role-to-temperature mapping are documented reconstructions of unspecified
details. The three selected roles receive 0.3, 0.6 and 0.9, with `top_p=0.9`.

ECHO's two phases share evidence and the selected panel, but not analyst answers.
There are six calls with no format repair. The threshold is 0.3. Conclusion type
is selected by summed confidence before candidate aggregation. Ties retain panel
insertion order. Multiple native agent candidates and disagreement flags are
retained; the single-error metric uses the highest-weight agent and the separately
selected step. No agent/step inconsistency is silently repaired.

Terminal outputs attach only to an immediately preceding agent action and keep
their raw index mapping. Structural adaptation on additional datasets must retain
their public context and original label semantics. The six methods share scoring
and infrastructure, not a replacement common algorithm.

