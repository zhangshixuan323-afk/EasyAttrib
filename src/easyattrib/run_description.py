"""Shared metadata binding for configured and restored experiments."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class RunDescription:
    """Store the experiment recipe needed to reopen a saved run."""

    dataset_request: dict | None = None
    reconstruction: dict | None = None
    defaults: dict = field(default_factory=dict)

    @classmethod
    def from_record(cls, record):
        """Restore a run description from its persisted metadata."""
        return cls(record.get("dataset_request"), record.get("reconstruction"))

    def bind(self, experiment, output):
        """Attach the persisted run description and output path to an experiment."""
        experiment.output = Path(output).resolve()
        experiment._description = self
        return experiment
