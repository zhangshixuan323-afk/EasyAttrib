"""Run after installing the complete EasyAttrib package (ECHO is included)."""

from datetime import datetime
from pathlib import Path

from easyattrib import Experiment, MockModel, compare, demo_dataset

root = Path("runs") / ("quickstart-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
dataset = demo_dataset()
results = [
    Experiment(dataset, method, model=MockModel()).run(root / method)
    for method in [
        "random",
        "all_at_once",
        "step_by_step",
        "binary_search",
        "a2p",
        "echo",
    ]
]
compare(results, root / "comparison.md")
compare(results, root / "comparison.csv")
print("Offline mock example:", root.resolve())
print("Mock results test execution only, not attribution quality.")
