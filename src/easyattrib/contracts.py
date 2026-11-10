"""Shared, side-effect-free public contract checks."""

import inspect

from .storage import dumps


def check_method(method):
    """Validate the method interface and serializable configuration."""
    for key in ("name", "version"):
        if (
            not isinstance(getattr(method, key, None), str)
            or not getattr(method, key).strip()
        ):
            raise ValueError(f"Method requires a nonempty {key}")
    if not callable(getattr(method, "predict", None)):
        raise ValueError("Method must implement predict(case, ctx)")
    inspect.signature(method.predict).bind(None, None)
    if not callable(getattr(method, "configuration", None)):
        raise ValueError(
            "Method must implement configuration() with all behavioral settings"
        )
    config = method.configuration()
    if not isinstance(config, dict):
        raise ValueError("configuration() must return a dictionary")
    dumps(config)
    return config


def check_task(task):
    """Require the supported built-in task and its scoring contract."""
    from .task import SingleErrorTask

    if task is None:
        return SingleErrorTask()
    if type(task) is not SingleErrorTask:
        raise ValueError(
            "Only the built-in SingleErrorTask is supported; custom scorers "
            "cannot be reopened"
        )
    return task


def check_execution_options(seed=0, repeats=1, retries=2):
    """Validate the seed, repeat count, and retry budget."""
    if (
        type(seed) is not int
        or type(repeats) is not int
        or repeats < 1
        or type(retries) is not int
        or retries < 0
    ):
        raise ValueError(
            "seed must be an integer; repeats positive; retries nonnegative"
        )


def check_model(method, model):
    """Require an explicit model when the method makes model calls."""
    from .methods import Random
    from .models import MockModel

    if model is None:
        if type(method) is not Random:
            raise ValueError(
                "A model is required; select MockModel() explicitly for offline runs"
            )
        model = MockModel()
    for name in ("configuration", "redact", "complete"):
        if not callable(getattr(model, name, None)):
            raise ValueError(f"Model must implement {name}()")
    if not isinstance(model.configuration(), dict):
        raise ValueError("Model configuration must be a dictionary")
    dumps(model.configuration())
    return model
