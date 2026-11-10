"""Offline M2 walkthrough: original, prompt variant, exported method and new method.

Run after installing requirements.txt. All scores are demonstrations, not research
results. For real datasets use configure_experiment and retain the same task,
model, sample list, seed and repeats across the compared Experiment objects.
"""

from datetime import datetime
from pathlib import Path

from easyattrib import (
    AllAtOnce,
    Experiment,
    MockModel,
    compare,
    create_method_template,
    demo_dataset,
    export_baseline,
    load_method,
    validate_method,
)


def main():
    """Demonstrate editable prompts, custom methods, validation, and comparison."""
    root = Path("runs") / (
        "method-development-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    )
    root.mkdir(parents=True)
    data, model = demo_dataset(), MockModel()
    original = AllAtOnce()
    variant = original.with_overrides(
        name="my-prompt",
        prompts={
            "system": original.prompt_templates()["system"]
            + " Distinguish root causes from later symptoms."
        },
    )
    exported_path = export_baseline(original, root / "editable_baseline")
    exported = load_method(str(exported_path.resolve()) + ":Method")
    template = create_method_template(root / "new_method.py")
    custom = load_method(
        str(template.resolve()) + ":MyMethod", parameters={"offset": 1}
    )
    response = (
        "Agent Name: Solver\nStep Number: 1\nReason for Mistake: Offline fixture."
    )
    for method in (original, variant, exported):
        report = validate_method(
            method, data.cases, responses={data.cases[0].id: [response]}
        )
        if not report.ok:
            raise RuntimeError(report.errors)
    assert validate_method(custom, data.cases).ok
    results = [
        Experiment(data, method, model, seed=42).run(root / str(i))
        for i, method in enumerate((original, variant, exported, custom))
    ]
    compare(results, root / "comparison.csv")
    compare(results, root / "comparison.md")
    print(
        "Offline walkthrough saved to "
        f"{root}"
        ". Mock scores do not measure attribution "
        "quality."
    )


if __name__ == "__main__":
    main()
