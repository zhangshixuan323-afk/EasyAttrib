"""Discover local Python dependencies without importing or executing them."""

import ast
from pathlib import Path


def local_sources(source: Path, *, explicit: bool = False) -> list[Path]:
    """Follow static local imports transitively; unrelated sibling files stay out.

    Literal import_module/__import__ calls are supported. Computed imports require
    source_files(), because their targets cannot be determined from source alone.
    Explicit files supplement this graph; they cannot hide a static dependency.
    """
    root = source.parent.resolve()
    pending = [source.resolve()]
    seen: set[Path] = set()

    def module_files(base: Path, name: str) -> list[Path]:
        parts = name.split(".") if name else []
        paths = [base.joinpath(*parts).with_suffix(".py")] if parts else []
        paths += [
            base.joinpath(*parts[:i], "__init__.py") for i in range(1, len(parts) + 1)
        ]
        return [
            p.resolve()
            for p in paths
            if p.is_file() and p.resolve().is_relative_to(root)
        ]

    while pending:
        path = pending.pop()
        if path in seen:
            continue
        seen.add(path)
        tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
        dynamic_names = {"__import__"}
        importlib_names = {"importlib"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    pending.extend(module_files(root, alias.name))
                    if alias.name == "importlib":
                        importlib_names.add(alias.asname or alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module == "importlib":
                    dynamic_names.update(
                        a.asname or a.name
                        for a in node.names
                        if a.name == "import_module"
                    )
                base = path.parent if node.level else root
                for _ in range(max(0, node.level - 1)):
                    base = base.parent
                prefix = node.module or ""
                pending.extend(module_files(base, prefix))
                for alias in node.names:
                    if alias.name != "*":
                        pending.extend(
                            module_files(
                                base, ".".join(filter(None, (prefix, alias.name)))
                            )
                        )
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            dynamic = (isinstance(func, ast.Name) and func.id in dynamic_names) or (
                isinstance(func, ast.Attribute)
                and func.attr == "import_module"
                and isinstance(func.value, ast.Name)
                and func.value.id in importlib_names
            )
            if not dynamic:
                continue
            target = (
                node.args[0]
                if node.args
                else next((kw.value for kw in node.keywords if kw.arg == "name"), None)
            )
            if (
                isinstance(target, ast.Constant)
                and isinstance(target.value, str)
                and not target.value.startswith(".")
            ):
                pending.extend(module_files(root, target.value))
            elif not explicit:
                raise ValueError(
                    "Computed/relative dynamic import in "
                    f"{path.name}"
                    "; declare source_files()"
                )
    return sorted(seen)
