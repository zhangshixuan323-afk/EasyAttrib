from pathlib import Path

from easyattrib import export_baseline

if __name__ == "__main__":
    export_baseline("all_at_once", Path(__file__).with_name("exported_method"))
    print(
        "Edit exported_method/algorithm.py or prompts.json, then select "
        "05-exported.yaml."
    )
