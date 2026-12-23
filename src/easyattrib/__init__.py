"""EasyAttrib public API. No model credentials or network are needed at import."""

__version__ = "0.4.0"
from .analysis import summarize
from .configuration import (
    ConfiguredExperiment,
    configure_experiment,
    configure_method,
    run_config,
)
from .data_preparation import prepare_dataset
from .datasets import demo_dataset, load_traceelephant, load_tracertraj, load_whowhen
from .development import (
    ValidationReport,
    create_method_template,
    export_baseline,
    load_dataset,
    load_method,
    load_model,
    validate_method,
)
from .experiment import Experiment
from .method_support import EditableMethod, fill_template
from .methods import A2P, AllAtOnce, BinarySearch, Random, StepByStep, get_method
from .models import MockModel, OpenAICompatibleModel, ScriptedModel
from .options import list_options
from .presentation import banner
from .results import Results, compare
from .schema import (
    Case,
    Context,
    Dataset,
    Event,
    JSONValue,
    Label,
    Method,
    Model,
    Prediction,
)
from .task import SingleErrorTask
from .user_api import create_project, export_prompts, resume, status
from .whowhen_pro import load_whowhen_pro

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
        "load_dataset",
        "load_method",
        "load_model",
        "validate_method",
        "export_baseline",
        "create_method_template",
    ),
}
# Compatibility exports intentionally include the historical names used by star imports.
__all__ = [
    "A2P",
    "AllAtOnce",
    "BinarySearch",
    "Case",
    "ConfiguredExperiment",
    "Context",
    "Dataset",
    "EditableMethod",
    "Event",
    "Experiment",
    "JSONValue",
    "Label",
    "Method",
    "MockModel",
    "Model",
    "OpenAICompatibleModel",
    "Prediction",
    "Random",
    "Results",
    "ScriptedModel",
    "SingleErrorTask",
    "StepByStep",
    "ValidationReport",
    "banner",
    "compare",
    "configure_experiment",
    "configure_method",
    "create_method_template",
    "create_project",
    "demo_dataset",
    "export_baseline",
    "export_prompts",
    "fill_template",
    "get_method",
    "list_options",
    "load_dataset",
    "load_method",
    "load_model",
    "load_traceelephant",
    "load_tracertraj",
    "load_whowhen",
    "load_whowhen_pro",
    "prepare_dataset",
    "resume",
    "run_config",
    "status",
    "summarize",
    "validate_method",
]
