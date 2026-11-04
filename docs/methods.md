# Method fidelity and implementation map

Methods retain their documented inference designs and explicit adaptations. User-selected model and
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

- Who&When: [paper v3](https://arxiv.org/html/2505.00212v3),
  [pinned API implementation](https://github.com/ag2ai/Agents_Failure_Attribution/blob/1bcbbd96ba563400cededae6189833b8ea59dcae/Automated_FA/Lib/utils.py).
- A2P: [paper v2](https://arxiv.org/html/2509.10401v2),
  [prompt source at fixed commit](https://github.com/ResearAI/A2P/blob/7953d780c85054721a7b4bf246bcf60a16bb28af/Automated_FA/Lib/utils.py).
- ECHO: [paper v2 and appendix](https://arxiv.org/html/2510.04886v2),
  especially Sections 3–4 and Appendices A.1, A.3, A.5 and A.7.

## Explicit reconstruction choices

The Who&When binary-search pseudocode describes testing the first half, while
the released prompt asks which half of the current interval contains the error.
The current implementation follows that released prompt interface. Both shrink
the interval, but their presented evidence differs; this choice is versioned and
must be retained in reproduction reports. If neither half is found, the method
uses randint(0,1), with 0 selecting upper. If both are found, upper takes priority.
Unlike upstream's process-global RNG, EasyAttrib uses a sample/repeat-local RNG.

Since 0.1.1, the three Who&When default prompts are extracted from the pinned API
source. Tests compare every message against execution of that source with fixed
responses, with task answers visible and no extra public context. The upstream
literal `{idx}` typo is deliberately preserved in step-by-step's user prompt.
Unexpected step responses continue, as upstream does; an explicit strict variant
can instead fail. No-answer mode removes the answer line; other datasets' public
context is explicitly prepended. These are recorded protocol adaptations.
All-at-once's structured parser checks required fields and valid step IDs;
upstream instead prints its raw response. Empty/incomplete responses and transport
errors use the toolkit's explicit failure states, not upstream console reporting.
`paper-reproduction` is a protocol label, not a switch that proves matching scores.

A2P retains the upstream three-phase prompt text,
with protocol-controlled reference-answer insertion and public context for new
datasets. These are method reproductions, not claims of byte-identical author runs.
No full-trace method discards the middle or tail of the log. Editable prompts,
parameters and source export are documented in [Modify a method](modify-method.md).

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
By default there are six calls with no format repair. The threshold is 0.3. Conclusion type
is selected by summed confidence before candidate aggregation. Ties retain panel
insertion order. Multiple native agent candidates and disagreement flags are
retained; the single-error metric uses the highest-weight agent and the separately
selected step. No agent/step inconsistency is silently repaired.

Terminal outputs attach only to an immediately preceding agent action and keep
their raw index mapping. Structural adaptation on additional datasets must retain
their public context and original label semantics. The six methods share scoring
and infrastructure, not a replacement common algorithm.

