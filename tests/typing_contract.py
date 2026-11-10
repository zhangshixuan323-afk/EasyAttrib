"""A statically checked example of the public method/context contract."""

from pathlib import Path
from typing import Any, assert_type

from easyattrib import A2P, Dataset, Experiment, MockModel, Results, compare, summarize
from easyattrib.schema import Case, Context, Method, Model, Prediction


class TypedMethod:
    """Demonstrate the statically checked method and context interfaces."""

    name = "typed-example"
    version = "1"

    def configuration(self) -> dict:
        """Return the serializable settings that identify this implementation."""
        return {}

    def predict(self, case: Case, ctx: Context) -> Prediction:
        """Attribute a failure using the visible case and execution context."""
        eligible = [event for event in case.events if event.attributable]
        event = ctx.rng.choice(eligible)
        return Prediction(event.actor, event.id, details={"selected": True})


method: Method = TypedMethod()
model: Model = MockModel()


def check_lifecycle_types(config: dict[str, Any], directory: Path) -> None:
    """Check the inferred public lifecycle types with the static analyzer."""
    experiment = Experiment.from_config(config, base_dir=directory)
    assert_type(experiment, Experiment)
    opened = Experiment.open(directory)
    assert_type(opened, Experiment)
    assert_type(opened.status(display=False), dict[str, Any])
    assert_type(opened.resume(progress=False), Results)
    assert_type(compare([directory, Results(directory)]), list[dict[str, Any]])
    assert_type(summarize([directory], varying=("seed",)), list[dict[str, Any]])


def check_typed_method_input(dataset: Dataset) -> None:
    """Check that a typed dataset, method, and model form an experiment."""
    Experiment(dataset, A2P(), MockModel())


def reject_invalid_public_inputs(experiment: Experiment) -> None:
    """Assert that the type checker rejects invalid public API inputs."""
    Experiment.open(7)  # type: ignore[arg-type]
    Experiment.from_config([])  # type: ignore[arg-type]
    experiment.status(display="yes")  # type: ignore[arg-type]
    experiment.resume(retry_failed="yes")  # type: ignore[arg-type]
    compare([42])  # type: ignore[list-item]
    summarize([], varying=[42])  # type: ignore[list-item]
