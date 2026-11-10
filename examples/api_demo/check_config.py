from pathlib import Path

from easyattrib import Experiment, validate_method

CONFIG = "01-baseline.yaml"

if __name__ == "__main__":
    experiment = Experiment.from_config(Path(__file__).parent / "configs" / CONFIG)
    report = validate_method(experiment.method)
    print("Static method contract valid:", report.ok)
    print("Errors:", report.errors)
    print(
        "No model request was made. Provider compatibility still requires a real run."
    )
