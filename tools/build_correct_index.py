"""Freeze both CORRECT rankings from the local Who&When replication artifacts."""

import argparse
import json
import sys
from pathlib import Path

import numpy as np


def main():
    """Build a portable index without including raw trajectories or model weights."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline_analysis", type=Path)
    parser.add_argument("data_root", type=Path)
    parser.add_argument("vectors", type=Path)
    args = parser.parse_args()
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path[:0] = [str(src), str(args.baseline_analysis / "correct")]
    from correct_detector import TOP_K, SchemaRetriever, load_subset, trajectory_key

    from easyattrib.datasets import load_whowhen
    from easyattrib_correct import trace_key

    library = args.baseline_analysis / "final baseline/correct/reference_library.json"
    refs = json.loads(library.read_text(encoding="utf-8"))["references"]
    schemas = {r["schema_key"]: r["schema"] for r in refs}
    with np.load(args.vectors, allow_pickle=False) as archive:
        vectors = dict(zip(archive["ids"].tolist(), archive["vectors"], strict=True))
    data = load_whowhen(args.data_root)
    traces = {trace_key(c): c.id.rsplit("/", 1)[0] for c in data.cases}
    if not (
        len(traces) == len(refs) == 184
        and set(traces.values()) == schemas.keys() == vectors.keys()
    ):
        raise ValueError("Expected matching Who&When traces, vectors and references")
    index = {"traces": traces, "schemas": schemas, "embedding": {}, "tfidf": {}}
    for subset in TOP_K:
        trajs, rows = load_subset(args.data_root, subset, schemas)
        for mode in ("embedding", "tfidf"):
            retriever = SchemaRetriever(trajs, rows, method=mode, vectors=vectors)
            for traj in trajs:
                index[mode][trajectory_key(traj)] = [
                    [s.schema_id, round(score, 9)]
                    for s, score in retriever.retrieve(traj)
                ]
    target = src / "easyattrib_correct/neighbors.json"
    target.write_text(
        json.dumps(index, sort_keys=True, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
