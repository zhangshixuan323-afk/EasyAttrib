import json
from pathlib import Path

import yaml

from easyattrib import Case, Dataset, Event, Experiment, Label, OpenAICompatibleModel

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    raw = json.loads((root / "benchmark.json").read_text(encoding="utf-8-sig"))
    cases, labels = [], {}
    for sample in raw["samples"]:
        case = sample["case"]
        cases.append(
            Case(**{**case, "events": tuple(Event(**e) for e in case["events"])})
        )
        labels[case["id"]] = Label(**sample["label"])
    dataset = Dataset(
        "local-import-of-whowhen",
        "1",
        tuple(cases),
        labels,
        provenance={
            "source_dataset": raw["source_dataset"],
            "source_version": raw["source_version"],
        },
    )
    dataset = dataset.subset([dataset.cases[0].id])
    backbone = root / "backbone.yaml"
    settings = yaml.safe_load(backbone.read_text(encoding="utf-8"))
    if settings.pop("backend") != "openai-compatible":
        raise ValueError("This demo uses a real compatible API backend")
    model = OpenAICompatibleModel(**settings, credential_file=str(backbone))
    Experiment(dataset, "all_at_once", model, seed=42).run(
        root / "runs/06-custom-benchmark", resume="auto"
    )
