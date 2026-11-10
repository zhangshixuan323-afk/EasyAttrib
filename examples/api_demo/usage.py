from pathlib import Path

from easyattrib import Results

if __name__ == "__main__":
    for record in sorted(Path(__file__).with_name("runs").glob("*/run.json")):
        usage = Results(record.parent).usage()
        print(record.parent.name)
        print("API attempts:", usage["api_attempts"])
        print("Input tokens:", usage["prompt_tokens"])
        print("Output tokens:", usage["completion_tokens"])
        print("Model time (seconds):", round(usage["elapsed_model_seconds"], 2))
        print(
            "Cost:",
            usage["cost"]
            if usage["cost"] is not None
            else "Unknown; check provider billing",
        )
