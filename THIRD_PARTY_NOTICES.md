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
The API prompt text is extracted from official commit
`1bcbbd96ba563400cededae6189833b8ea59dcae` (Automated_FA/Lib/utils.py).
The upstream file is retained as an offline test fixture with SHA-256
`4bb3d5d206b7d044c47109fadac62c7f02b61f0f69696ea0f6b18d21e5cafcfe`.
Its MIT notice is preserved in `licenses/WhoWhen-MIT.txt`.
Changes: public input contracts, protocol-controlled answer visibility, optional
public context, native event IDs, per-sample RNG, strict output validation and
durable call recording. Historical local experiment outputs are not bundled.

No dataset is included in the distributions. Users obtain data from its publisher
and retain the applicable dataset licenses and revision records.

