"""Human-readable English terminal output; raw research records remain available."""

from rich.console import Console
from rich.progress import (
    Progress,
    SpinnerColumn,
    TextColumn,
    BarColumn,
    TaskProgressColumn,
    TimeElapsedColumn,
)

console = Console(highlight=False)


def line(label, value):
    console.print(f"{label}: {value}", markup=False)


def show_status(state):
    line("Experiment", state.get("output"))
    line("Status", state["state"])
    if "total_samples" in state:
        line(
            "Progress",
            f"{state['progress_percent']:.1f}% ({state['recorded_samples']}/{state['total_samples']})",
        )
        for key in (
            "successful_samples",
            "abstained_samples",
            "failed_samples",
            "pending_samples",
            "completed_responses",
            "unconfirmed_requests",
        ):
            line(key.replace("_", " ").capitalize(), state[key])


class RunProgress:
    def __init__(self):
        self.progress = Progress(
            SpinnerColumn(),
            TextColumn("{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            TextColumn("{task.completed:.0f}/{task.total:.0f}"),
            TimeElapsedColumn(),
            console=console,
            transient=True,
        )
        self.progress.start()
        self.task = self.progress.add_task("Evaluating", total=1)

    def update(self, state):
        self.progress.update(
            self.task, total=state["total_samples"], completed=state["recorded_samples"]
        )

    def close(self):
        self.progress.stop()


def show_result(result, state, report):
    show_status(state)
    for row in result.table():
        line("Repeat", row["repeat"] + 1)
        for key, label in (
            ("agent_accuracy", "Agent accuracy"),
            ("step_accuracy", "Step accuracy"),
            ("joint_accuracy", "Joint accuracy"),
            ("valid_prediction_rate", "Valid prediction rate"),
            ("step_within_1_accuracy", "Step accuracy +/-1"),
            ("step_within_3_accuracy", "Step accuracy +/-3"),
            ("step_within_5_accuracy", "Step accuracy +/-5"),
        ):
            line(label, f"{row[key]:.2%}")
        line(
            "Step MAE (valid predictions)",
            "N/A" if row["step_mae"] is None else f"{row['step_mae']:.3f}",
        )
        if row["step_tolerance"] not in {0, 1, 3, 5}:
            line(
                f"Step accuracy +/-{row['step_tolerance']}", f"{row['step_within_k_accuracy']:.2%}"
            )
    line("Report", report)
    if state["failed_samples"]:
        console.print(
            "Some samples failed. Inspect the report for errors; progress is not accuracy."
        )


def banner():
    console.print(
        r"""
  _____                 _   _   _        _ _
 | ____|__ _ ___ _   _  / \ | |_| |_ _ __(_) |__
 |  _| / _` / __| | | |/ _ \| __| __| '__| | '_ \
 | |__| (_| \__ \ |_| / ___ \ |_| |_| |  | | |_) |
 |_____\__,_|___/\__, /_/   \_\__|\__|_|  |_|_.__/
                 |___/
            Agent Failure Attribution
""",
        markup=False,
    )
