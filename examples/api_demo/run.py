from pathlib import Path

from easyattrib import Experiment

# Change only this filename when selecting another experiment.
CONFIG = "01-baseline.yaml"

if __name__ == "__main__":
    experiment = Experiment.from_config(Path(__file__).parent / "configs" / CONFIG)
    experiment.run(resume="auto")
