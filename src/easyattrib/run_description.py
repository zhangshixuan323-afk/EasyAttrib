"""Shared metadata binding for configured and restored experiments."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class RunDescription:
    dataset_request: dict | None = None
    reconstruction: dict | None = None
    defaults: dict = field(default_factory=dict)

    @classmethod
    def from_record(cls, record):
        return cls(record.get("dataset_request"), record.get("reconstruction"))

    def bind(self, experiment, output):
        experiment.output = Path(output).resolve()
        experiment._description = self
        return experiment
