"""Create offline summary and error-analysis examples after installing EasyAttrib."""

from datetime import datetime
from pathlib import Path

from easyattrib import Experiment, MockModel, demo_dataset, summarize

root = Path("runs") / ("research-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
runs = [
    Experiment(demo_dataset(), "all_at_once", MockModel(), seed=seed).run(
        root / str(seed), progress=False
    )
    for seed in (0, 1, 2)
]
summarize(runs, varying=("seed",), output=root / "summary.csv")
runs[1].save_html(root / "analysis.html", other=runs[0])
print("Offline synthetic example:", root.resolve())
