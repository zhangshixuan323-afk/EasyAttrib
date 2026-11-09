"""A statically checked example of the public method/context contract."""

from easyattrib.schema import Case, Context, Method, Model, Prediction
from easyattrib.models import MockModel


class TypedMethod:
    name = "typed-example"
    version = "1"

    def configuration(self) -> dict:
        return {}

    def predict(self, case: Case, ctx: Context) -> Prediction:
        eligible = [event for event in case.events if event.attributable]
        event = ctx.rng.choice(eligible)
        return Prediction(event.actor, event.id, details={"selected": True})


method: Method = TypedMethod()
model: Model = MockModel()


from pathlib import Path
from typing import Any, assert_type
from easyattrib import Experiment, Results, compare, summarize


def check_lifecycle_types(config: dict[str, Any], directory: Path) -> None:
    experiment = Experiment.from_config(config, base_dir=directory)
    assert_type(experiment, Experiment)
    opened = Experiment.open(directory)
    assert_type(opened, Experiment)
    assert_type(opened.status(display=False), dict[str, Any])
    assert_type(opened.resume(progress=False), Results)
    assert_type(compare([directory, Results(directory)]), list[dict[str, Any]])
    assert_type(summarize([directory], varying=("seed",)), list[dict[str, Any]])


from easyattrib import A2P, Dataset, MockModel


def check_typed_method_input(dataset: Dataset) -> None:
    Experiment(dataset, A2P(), MockModel())


def reject_invalid_public_inputs(experiment: Experiment) -> None:
    Experiment.open(7)  # type: ignore[arg-type]
    Experiment.from_config([])  # type: ignore[arg-type]
    experiment.status(display="yes")  # type: ignore[arg-type]
    experiment.resume(retry_failed="yes")  # type: ignore[arg-type]
    compare([42])  # type: ignore[list-item]
    summarize([], varying=[42])  # type: ignore[list-item]
