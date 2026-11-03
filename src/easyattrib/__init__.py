"""EasyAttrib public API. No model credentials or network are needed at import."""
__version__ = "0.1.0"
from .schema import Case, Event, Label, Prediction, Dataset, Method
from .task import SingleErrorTask
from .experiment import Experiment
from .results import Results, compare
from .models import OpenAICompatibleModel, MockModel, ScriptedModel
from .methods import Random, AllAtOnce, StepByStep, BinarySearch, A2P, get_method
from .datasets import load_whowhen, load_tracertraj, load_traceelephant, demo_dataset
from .configuration import ConfiguredExperiment, configure_experiment, run_config

