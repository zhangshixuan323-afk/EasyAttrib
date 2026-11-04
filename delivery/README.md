# EasyAttrib M1 local distribution

Unzip this package anywhere. You do not need the source repository or a hosted
service. See `START_HERE.md` for the full Chinese user guide.

On Windows, open PowerShell in the extracted folder. Discover an available
Python first; no pre-existing installation path is assumed:

```powershell
python --version
```

If it reports Python 3.11 or newer, run `python -m venv .venv`.
Otherwise try `py -3 --version`; if that reports a suitable version, run
`py -3 -m venv .venv`. If neither command works, install Python 3.11+ from
[python.org](https://www.python.org/downloads/windows/), reopen your terminal,
and check again. Stop if a step fails.

Then verify and use the environment you just created:

```powershell
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip --version
.\.venv\Scripts\python.exe -m pip install --no-index --find-links wheels easyattrib==0.1.0 easyattrib-echo==0.1.0
.\.venv\Scripts\python.exe -c "import easyattrib, easyattrib_echo; print('EasyAttrib', easyattrib.__version__, 'installed successfully')"
```

Download a real dataset from its publisher. Edit `user_project/experiment.json`
with your dataset path, selected method, model ID, base URL and generation
parameters. Set the named credential environment variable in your terminal.
Paths in the config resolve relative to the config file, not the current directory.
The starter selects five samples unless you explicitly change `dataset.limit`.

```powershell
.\.venv\Scripts\python.exe user_project/run.py
.\.venv\Scripts\python.exe user_project/results.py runs/a2p-first
```

`random` runs on your real dataset without model credentials. Other methods use
your configured Chat Completions compatible service. This starter does not use a
mock model or inject artificial interruption points.

To resume after Ctrl+C, set `resume` to true in the same config and run again.
Unknown request outcomes need explicit `retry_failed` and `replay_uncertain`
before resending. Keep settings and code unchanged for the same experiment.

Raw datasets and model keys are not distributed. Optional Parquet support needs
`pyarrow`, installed separately. JSON and JSONL inputs need no extra dependency.
The archive contains SHA256SUMS for its shipped files. It has not been uploaded
to a package index. Windows/Python 3.12 is locally verified; other platforms and
live model quality remain pending as follow-up work. M1 was closed as a project
milestone by the owner's decision on 2026-11-04; this does not claim live validation.
