# EasyAttrib extension project

This project needs no API key and no network. It shows a user dataset
(`my_dataset.py`), a model-based method (`my_method.py`) and a model transport
(`my_model.py`). The configuration loads all three by `entry`. The scores check
the workflow only. They do not measure attribution quality.

Run every command in this folder. Paths in YAML files are relative to the YAML
file. Paths on the command line are relative to the current folder.

## 1. Check the method and prepare the data

    easyattrib method validate -c extension.yaml
    easyattrib method validate -c extension.yaml --mode samples --responses responses.yaml
    easyattrib prepare -c extension.yaml

The first command checks the method contract only. It reads no data and builds
no model. The second command runs each sample with the scripted responses in
`responses.yaml` instead of a model.

## 2. Run, resume and compare

    easyattrib run -c extension.yaml
    easyattrib run -c extension.yaml --set method=all_at_once --output runs/all_at_once
    easyattrib resume runs/extension
    easyattrib compare runs/extension runs/all_at_once --out runs/compare.md

`resume` rebuilds the method and the model from their saved entries in a new
process. It refuses to continue when their code or parameters changed.

## 3. Edit a built-in prompt

    easyattrib method prompts prompts/all_at_once --method all_at_once

Edit `prompts/all_at_once/system.txt`. Then run:

    easyattrib run -c variant.yaml

## 4. Export and edit a built-in method

    easyattrib method export exported_all_at_once --method all_at_once
    easyattrib method validate --entry ./exported_all_at_once:Method
    easyattrib method validate -c extension.yaml --mode samples --set "method={entry: ./exported_all_at_once:Method}" --responses responses-all_at_once.yaml
    easyattrib run -c extension.yaml --set "method={entry: ./exported_all_at_once:Method}" --output runs/exported

## 5. Analyze saved runs offline

    easyattrib run -c extension.yaml --set experiment.seed=7 --output runs/extension-seed7
    easyattrib summarize runs/extension runs/extension-seed7 --vary seed
    easyattrib inspect runs/extension case-001
    easyattrib usage runs
    easyattrib rescore runs/extension
    easyattrib diff runs/all_at_once runs/extension --out runs/diff.html

`compare` accepts only identical protocols. `summarize` groups runs by the
variables that you name with `--vary`. All other settings must match.

## 6. Start a new method

    easyattrib method template my_new_method.py
    easyattrib method validate --entry ./my_new_method.py:MyMethod

Add `--json` to any command for one machine-readable JSON document on stdout.
