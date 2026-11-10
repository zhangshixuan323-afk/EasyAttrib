"""A user's own dataset and method, using only the public Python API."""

import argparse

from easyattrib import Case, Dataset, Event, Experiment, Label, MockModel, Prediction


class LastEvent:
    """Demonstrate a custom method that selects the final attributable event."""

    name = "manual-last-event"
    version = "1"

    def configuration(self):
        """Return the serializable settings that identify this implementation."""
        return {"policy": "last-attributable-event-demo"}

    def predict(self, case, ctx):
        """Attribute a failure using the visible case and execution context."""
        event = [e for e in case.events if e.attributable][-1]
        return Prediction(event.actor, event.id, "Teaching example; no label access.")


def main():
    """Run a custom dataset with the last-event attribution method."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output")
    args = parser.parse_args()
    case = Case(
        "my-case",
        (
            Event(
                "source-step-17",
                "Planner",
                "Compute 2 + 2.",
                source_ref="trace.json#/events/0",
            ),
            Event(
                "source-step-41",
                "Solver",
                "2 + 2 = 5.",
                source_ref="trace.json#/events/1",
            ),
        ),
        question="What is 2 + 2?",
        reference_answer="4",
    )
    data = Dataset(
        "my-synthetic-data",
        "1",
        (case,),
        {case.id: Label("Solver", "source-step-41", "Wrong addition")},
        provenance={"synthetic": True},
    )
    result = Experiment(data, LastEvent(), seed=42, model=MockModel()).run(args.output)
    print(result.table())
    result.save_report(result.directory / "report.md")


if __name__ == "__main__":
    main()
