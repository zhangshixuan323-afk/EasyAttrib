"""Copy one publisher-provided real case into a user-editable local data format."""

import json
from dataclasses import asdict
from pathlib import Path

from easyattrib import prepare_dataset

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    data = prepare_dataset("whowhen", limit=1, cache_dir=root / ".cache/datasets")
    case = data.cases[0]
    value = {
        "source_dataset": data.name,
        "source_version": data.version,
        "samples": [{"case": asdict(case), "label": asdict(data.labels[case.id])}],
    }
    with (root / "benchmark.json").open("x", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=2)
    print(
        "benchmark.json contains a real Who&When case, not a new independent benchmark."
    )
