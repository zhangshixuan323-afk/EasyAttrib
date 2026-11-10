"""Run a pinned recipe, or generate its reference table without model calls."""

import argparse
from pathlib import Path

from easyattrib.reproduction import reference_table, run_recipe

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recipe", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--run", action="store_true", help="Download data and call the real model"
    )
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--cache-dir", type=Path)
    parser.add_argument(
        "--results", type=Path, help="Existing recipe run; offline table only"
    )
    args = parser.parse_args()
    if args.run:
        if args.results:
            parser.error("--results and --run are mutually exclusive")
        run_recipe(
            args.recipe, args.output, cache_dir=args.cache_dir, resume=args.resume
        )
    else:
        if args.resume:
            parser.error("--resume requires --run")
        reference_table(args.recipe, args.results, args.output)
