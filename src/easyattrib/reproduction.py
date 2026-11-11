"""Pinned Who&When recipes with explicit reference-versus-measured tables."""

import json
from pathlib import Path

from .data_preparation import _catalog, prepare_dataset
from .experiment import Experiment, implementation_identity
from .methods import get_method
from .models import OpenAICompatibleModel
from .results import Results, export
from .storage import digest, run_lock
from .task import SingleErrorTask

RECIPE_DIRECTORY = Path(__file__).with_name("recipes")


def list_recipes():
    """List the pinned recipes shipped with the package; no data or model access.

    Returns:
        One summary per recipe: name, id, file, method, dataset and status.
    """
    rows = []
    for path in sorted(RECIPE_DIRECTORY.glob("*.json")):
        recipe = json.loads(path.read_text(encoding="utf-8"))
        rows.append(
            {
                "name": path.stem,
                "id": recipe["id"],
                "path": str(path),
                "method": recipe["method"],
                "dataset": recipe["dataset"]["name"],
                "subset": recipe["dataset"].get("subset"),
                "samples": len(recipe["dataset"]["files"]),
                "model": recipe["model"]["model"],
                "comparability": recipe["comparability"],
                "measurement_status": recipe["measurement_status"],
            }
        )
    return rows


def recipe_path(name):
    """Resolve a shipped recipe name or id, or an existing recipe file path.

    Args:
        name: Recipe file stem, recipe id, or a path to a recipe JSON file.

    Returns:
        The resolved recipe file path.

    Raises:
        ValueError: No shipped recipe or file matches the name.
    """
    candidate = Path(name)
    if candidate.suffix.lower() == ".json" and candidate.is_file():
        return candidate.resolve()
    for row in list_recipes():
        if name in {row["name"], row["id"]}:
            return Path(row["path"])
    names = ", ".join(row["name"] for row in list_recipes()) or "none"
    raise ValueError(f"Unknown recipe {name!r}; shipped recipes: {names}")


def read_recipe(path):
    """Load a reproduction recipe and resolve its referenced configuration paths."""
    recipe = json.loads(Path(path).read_text(encoding="utf-8"))
    catalog = _catalog()
    expected = recipe["dataset"]
    files = {
        name: checksum
        for name, checksum in catalog["files"].items()
        if name.startswith("Who&When/" + expected["subset"] + "/")
    }
    if expected["revision"] != catalog["revision"] or expected["files"] != files:
        raise ValueError("Recipe does not match the bundled pinned dataset catalog")
    task = SingleErrorTask(**recipe["task"])
    if task.version != "single-error-2":
        raise ValueError("Unsupported recipe scorer")
    return recipe


def run_recipe(recipe_path, output, *, cache_dir=None, resume=False):
    """Run the selected real model.

    This may incur charges from the configured model provider.
    """
    recipe = read_recipe(recipe_path)
    # Validate components before downloading the pinned dataset.
    method = get_method(recipe["method"])
    model = OpenAICompatibleModel(**recipe["model"])
    task = SingleErrorTask(**recipe["task"])
    from .contracts import check_execution_options

    check_execution_options(**recipe["experiment"])
    if resume:
        result = Results(output)
        verify_recipe_run(recipe, result)
        result = Experiment.open(output).resume()
    else:
        data = prepare_dataset(
            "whowhen", subset=recipe["dataset"]["subset"], cache_dir=cache_dir
        )
        result = Experiment(data, method, model, task=task, **recipe["experiment"]).run(
            output
        )
    reference_table(recipe_path, result, Path(output) / "reference-comparison.csv")
    result.save_html(Path(output) / "analysis.html")
    return result


def verify_recipe_run(recipe, result):
    """Check that a recorded run matches the reproduction recipe."""
    protocol = result.run["protocol"]
    provenance = result.run["dataset_provenance"]
    expected_files = {
        k.removeprefix("Who&When/"): v for k, v in recipe["dataset"]["files"].items()
    }
    if (
        protocol["dataset"] != recipe["dataset"]["name"]
        or provenance.get("files") != expected_files
        or provenance.get("preparation", {}).get("revision")
        != recipe["dataset"]["revision"]
        or protocol["sample_ids"] != provenance.get("selected_sample_ids")
        or protocol["task"] != recipe["task"]
        or digest(protocol["model"])
        != digest(OpenAICompatibleModel(**recipe["model"]).configuration())
        or result.run["method"] != implementation_identity(get_method(recipe["method"]))
        or any(protocol[k] != recipe["experiment"][k] for k in ("seed", "repeats"))
        or result.run["retries"] != recipe["experiment"]["retries"]
    ):
        raise ValueError(
            "Run does not match recipe data, method, model or scoring conditions"
        )


def reference_table(recipe_path, result=None, output=None):
    """Compare measured attribution metrics with the recipe's published values."""
    if result is None:
        return _reference_table(recipe_path, output=output)
    result = result if isinstance(result, Results) else Results(result)
    with run_lock(result.directory):
        return _reference_table(recipe_path, result, output)


def _reference_table(recipe_path, result=None, output=None):
    """No model calls. Missing measurements stay null, never become mock scores."""
    recipe = read_recipe(recipe_path)
    measured = None
    if result is not None:
        result = result if isinstance(result, Results) else Results(result)
        verify_recipe_run(recipe, result)
        metrics = result._current_metrics()["repeats"]
        if any(m["status_counts"].get("unfinished", 0) for m in metrics):
            raise ValueError(
                "Recipe run is unfinished; reference comparison requires a complete run"
            )
        measured = result.table()
    rows = []
    for metric, value in recipe["reference"]["metrics"].items():
        actual = (
            None
            if measured is None
            else sum(r[metric] for r in measured) / len(measured)
        )
        rows.append(
            {
                "metric": metric,
                "paper_reference": value,
                "project_measured": actual,
                "difference": None if actual is None else actual - value,
                "status": "not_run" if actual is None else "measured_adaptation",
                "comparability": recipe["comparability"],
                "source": recipe["reference"]["source"],
            }
        )
    if output is not None:
        export(rows, output)
    return rows
