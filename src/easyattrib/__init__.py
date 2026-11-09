"""EasyAttrib public API. No model credentials or network are needed at import."""

__version__ = "0.1.9"
from .schema import Case, Event, Label, Prediction, Dataset, Method, Context, Model, JSONValue
from .task import SingleErrorTask
from .experiment import Experiment
from .results import Results, compare
from .analysis import summarize
from .models import OpenAICompatibleModel, MockModel, ScriptedModel
from .methods import Random, AllAtOnce, StepByStep, BinarySearch, A2P, get_method
from .datasets import load_whowhen, load_tracertraj, load_traceelephant, demo_dataset
from .data_preparation import prepare_dataset
from .configuration import ConfiguredExperiment, configure_experiment, run_config
from .configuration import configure_method
from .method_support import EditableMethod, fill_template
from .development import (
    load_method,
    create_method_template,
    export_baseline,
    validate_method,
    ValidationReport,
)
from .user_api import status, resume, export_prompts, create_project
from .presentation import banner
from .options import list_options


# Recommended public surface. Existing top-level imports remain compatible.
_PUBLIC_API = {
    "experiments": (
        "Experiment",
        "Results",
        "summarize",
        "compare",
        "status",
        "resume",
        "list_options",
        "export_prompts",
        "create_project",
    ),
    "extensions": (
        "Case",
        "Event",
        "Label",
        "Prediction",
        "Dataset",
        "Method",
        "SingleErrorTask",
        "OpenAICompatibleModel",
        "MockModel",
        "EditableMethod",
        "ValidationReport",
        "prepare_dataset",
        "demo_dataset",
        "get_method",
        "load_method",
        "validate_method",
        "export_baseline",
        "create_method_template",
    ),
}
# Compatibility exports intentionally include the historical names used by star imports.
__all__ = [
    "Context",
    "Model",
    "JSONValue",
    "Case",
    "Event",
    "Label",
    "Prediction",
    "Dataset",
    "Method",
    "SingleErrorTask",
    "Experiment",
    "Results",
    "summarize",
    "compare",
    "OpenAICompatibleModel",
    "MockModel",
    "ScriptedModel",
    "Random",
    "AllAtOnce",
    "StepByStep",
    "BinarySearch",
    "A2P",
    "get_method",
    "load_whowhen",
    "load_tracertraj",
    "load_traceelephant",
    "demo_dataset",
    "prepare_dataset",
    "ConfiguredExperiment",
    "configure_experiment",
    "run_config",
    "configure_method",
    "EditableMethod",
    "fill_template",
    "load_method",
    "create_method_template",
    "export_baseline",
    "validate_method",
    "ValidationReport",
    "status",
    "resume",
    "export_prompts",
    "create_project",
    "banner",
    "list_options",
]
