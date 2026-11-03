# Third-party sources

The A2P prompt is adapted from ResearAI/A2P at commit
`7953d780c85054721a7b4bf246bcf60a16bb28af`. Its MIT notice is preserved in
`licenses/A2P-MIT.txt`. Changes: the caller supplies the full numbered trace;
reference answers are controlled by the experiment protocol; no historical
shared compressor or fixed model service is used.

ECHO extraction, voting and role logic are adapted from the appendix of
Adi Banerjee, Anirudh Nair and Tarik Borogovac, “Where Did It All Go Wrong?
A Hierarchical Look into Multi-Agent Error Attribution”, arXiv:2510.04886v2,
licensed CC BY 4.0: https://creativecommons.org/licenses/by/4.0/.
The local `echo_paper` reconstruction informed the implementation. Changes include
an independent public-API package, expanded contexts by default, public immutable
inputs, native-event mapping, no format-repair calls, and caller-supplied transport.
See `docs/methods.md` for reconstruction choices. This is not an official release.

Who&When's method designs and historical scorer behavior are described in
Shaokun Zhang et al., “Which Agent Causes Task Failures and When?”,
arXiv:2505.00212v2, and https://github.com/ag2ai/Agents_Failure_Attribution.
The baseline control flows and compatibility calculation are independently
implemented here. Historical local experiment outputs are not bundled.

No dataset is included in the distributions. Users obtain data from its publisher
and retain the applicable dataset licenses and revision records.

