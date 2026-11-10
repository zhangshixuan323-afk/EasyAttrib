from pathlib import Path

from easyattrib import compare

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    compare(
        [root / "runs/01-baseline", root / "runs/02-prompt"],
        output=root / "comparison.csv",
    )
    compare(
        [root / "runs/01-baseline", root / "runs/02-prompt"],
        output=root / "comparison.md",
    )
    print("Comparison saved to comparison.csv and comparison.md. No model calls.")
