"""Run a configuration through the installed EasyAttrib public API."""
import json
from pathlib import Path
import sys
from easyattrib import configure_experiment

if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise SystemExit("Usage: python examples/configured_run.py configs/experiment.json")
        config = sys.argv[1]
        job = configure_experiment(config)
        print(f"Output: {job.output}", flush=True)
        result = job.run()
        print(json.dumps(result.rescore(), ensure_ascii=False, indent=2))
        result.save_report(job.output / "report.csv")
        result.save_report(job.output / "report.md")
        if any(r["status"] not in {"ok", "abstained"} for r in result.predictions()):
            raise SystemExit(2)
    except KeyboardInterrupt:
        print("\nInterrupted. Keep settings and output; set resume=true to continue.")
        raise SystemExit(130)
