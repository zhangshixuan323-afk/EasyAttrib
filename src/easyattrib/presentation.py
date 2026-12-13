"""Human-readable English terminal output; raw research records remain available."""

from contextlib import contextmanager

from rich.console import Console
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)

console = Console(highlight=False)


@contextmanager
def use_console(*, stderr=False, quiet=False):
    """Temporarily route all human-readable output to stderr or suppress it.

    Progress, data preparation, status and interruption messages read the shared
    console when they print, so machine-readable callers can keep stdout clean.

    Args:
        stderr: Write human-readable output to standard error.
        quiet: Suppress human-readable output.

    Yields:
        The console that is active inside the context.
    """
    global console
    previous = console
    console = Console(highlight=False, stderr=stderr, quiet=quiet)
    try:
        yield console
    finally:
        console = previous


def line(label, value):
    """Print one labeled status value to the console."""
    console.print(f"{label}: {value}", markup=False)


def show_status(state):
    """Display run progress, outcomes, and usage in the console."""
    line("Experiment", state.get("output"))
    line("Status", state["state"])
    if "total_samples" in state:
        line(
            "Progress",
            (
                f"{state['progress_percent']:.1f}"
                "% ("
                f"{state['recorded_samples']}"
                "/"
                f"{state['total_samples']}"
                ")"
            ),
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
    """Render a live console display for experiment execution."""

    def __init__(self):
        """Start a console progress display for the current experiment."""
        self.progress = Progress(
            SpinnerColumn(),
            TextColumn("{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            TextColumn("{task.completed:.0f}/{task.total:.0f}"),
            TextColumn("{task.fields[summary]}"),
            TimeElapsedColumn(),
            TextColumn("ETA"),
            TimeRemainingColumn(),
            console=console,
            transient=True,
        )
        self.progress.start()
        self.task = self.progress.add_task("Evaluating", total=1, summary="")

    def update(self, state):
        """Refresh the progress display from the latest execution state."""
        ok = state.get("successful_samples", 0)
        failed = state.get("failed_samples", 0)
        calls = state.get("completed_responses", 0)
        summary = f"ok:{ok} fail:{failed} calls:{calls}"
        self.progress.update(
            self.task,
            total=state["total_samples"],
            completed=state["recorded_samples"],
            summary=summary,
        )

    def close(self):
        """Stop the live progress display and release its console resources."""
        self.progress.stop()


def show_result(result, state, report):
    """Display the completed attempt and the location of its report."""
    show_status(state)
    for row in result.table():
        line("Repeat", row["repeat"] + 1)
        if "falat_reported_samples" in row:
            total = row["falat_reported_samples"]
            line(
                "FALAT samples with verification criteria and counterfactual tests",
                f"{row['falat_samples_with_both_checks']}/{total}",
            )
            line(
                "FALAT samples using fallback",
                f"{row['falat_samples_with_fallback']}/{total}",
            )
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
                f"Step accuracy +/-{row['step_tolerance']}",
                f"{row['step_within_k_accuracy']:.2%}",
            )
    line("Report", report)
    if state["failed_samples"]:
        console.print(
            "Some samples failed. Inspect the report for errors; progress is "
            "not accuracy."
        )


def banner():
    """Print the command-line application banner."""
    console.print(
        (
            "\n  _____                 _   _   _        _ _\n | ____|__ _ ___ _  "
            " _  / \\ | |_| |_ _ __(_) |__\n |  _| / _` / __| | | |/ _ \\| __| "
            "__| '__| | '_ \\\n | |__| (_| \\__ \\ |_| / ___ \\ |_| |_| |  | | "
            "|_) |\n |_____\\__,_|___/\\__, /_/   \\_\\__|\\__|_|  |_|_.__/\n    "
            "             |___/\n            Agent Failure Attribution\n"
        ),
        markup=False,
    )
