"""Offline inspection and export using the installed Python API."""
import argparse
import json
from pathlib import Path
from easyattrib import Results, compare


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="+", help="Run directories")
    parser.add_argument("--sample", help="Inspect one sample in one run")
    parser.add_argument("--repeat", type=int, default=0)
    parser.add_argument("--out", type=Path, help="Export .csv or .md")
    args = parser.parse_args()
    results = [Results(p) for p in args.runs]
    if args.sample:
        if len(results) != 1:
            parser.error("--sample requires exactly one run")
        print(json.dumps(results[0].inspect(args.sample, args.repeat), ensure_ascii=False, indent=2))
    elif len(results) == 1:
        print(json.dumps(results[0].rescore(), ensure_ascii=False, indent=2))
        print(json.dumps(results[0].usage(), ensure_ascii=False, indent=2))
        if args.out:
            results[0].save_report(args.out)
    else:
        print(json.dumps(compare(results, args.out), ensure_ascii=False, indent=2))
