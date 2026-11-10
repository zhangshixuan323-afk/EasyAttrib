"""Extract literal prompt templates from the pinned upstream test fixture (offline)."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
tree = ast.parse(
    (ROOT / "tests/fixtures/whowhen/utils.py.txt").read_text(encoding="utf-8")
)
variables = {
    k: "{{" + k + "}}"
    for k in (
        "problem",
        "ground_truth",
        "chat_content",
        "current_conversation_history",
        "idx",
        "agent_name",
        "answer",
        "chat_segment_content",
        "range_description",
        "upper_half_desc",
        "lower_half_desc",
    )
}
prompts = {}
for function in tree.body:
    if not isinstance(function, ast.FunctionDef):
        continue
    if function.name in ("all_at_once", "step_by_step"):
        node = next(
            n.value
            for n in ast.walk(function)
            if isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "prompt" for t in n.targets)
        )
        prompts[function.name] = eval(
            compile(ast.Expression(node), "<upstream-prompt>", "eval"), {}, variables
        )
    elif function.name == "_construct_binary_search_prompt":
        node = next(n.value for n in ast.walk(function) if isinstance(n, ast.Return))
        prompts["binary_search"] = eval(
            compile(ast.Expression(node), "<upstream-prompt>", "eval"), {}, variables
        )
header = '''"""Who&When API prompts, extracted verbatim; see licenses/WhoWhen-MIT.txt.

Commit: 1bcbbd96ba563400cededae6189833b8ea59dcae
Source SHA256: 4bb3d5d206b7d044c47109fadac62c7f02b61f0f69696ea0f6b18d21e5cafcfe
Double-brace fields are substituted once; the upstream literal {idx} is retained.
"""
UPSTREAM_COMMIT = "1bcbbd96ba563400cededae6189833b8ea59dcae"
'''


def prompt_source(name, value):
    """Render one prompt constant without changing its text or exceeding 88 columns."""
    lines = [f"{name.upper()} = ("]
    while value:
        size = min(len(value), 70)
        while len(ascii(value[:size])) > 78:
            size -= 1
        if size < len(value):
            boundary = value.rfind(" ", 0, size)
            if boundary > size // 2:
                size = boundary + 1
        lines.append("    " + ascii(value[:size]))
        value = value[size:]
    return "\n".join([*lines, ")"])


(ROOT / "src/easyattrib/whowhen_prompts.py").write_text(
    header
    + "\n\n"
    + "\n".join(prompt_source(name, value) for name, value in prompts.items())
    + "\n",
    encoding="utf-8",
)
