"""Verify the shipped user workflow in a clean venv on native Who&When JSON.

Only random attribution is executed. No synthetic model or live model request.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import venv
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
mkdir = os.mkdir


def inherited(path, mode=0o777, *, dir_fd=None):
    return mkdir(path, 0o777, dir_fd=dir_fd)


def verify():
    scratch = ROOT / ".tools"
    archive_path = ROOT / "dist/easyattrib-m1-0.1.0.zip"
    native_data = ROOT / "data/whowhen-json/Who&When"
    with patch("os.mkdir", inherited):
        with tempfile.TemporaryDirectory(prefix="delivery-check-", dir=scratch) as directory:
            work = Path(directory).resolve()
            assert work.is_relative_to(scratch.resolve())
            bundle, environment = work / "unpacked", work / ".venv"
            with zipfile.ZipFile(archive_path) as archive:
                assert all((bundle / name).resolve().is_relative_to(bundle.resolve()) for name in archive.namelist())
                archive.extractall(bundle)
            for line in (bundle / "SHA256SUMS").read_text().splitlines():
                expected, name = line.split("  ", 1)
                assert hashlib.sha256((bundle / name).read_bytes()).hexdigest() == expected
            # Install local wheels into a genuinely isolated environment. ensurepip
            # is unnecessary: the host pip can install offline into this target.
            venv.EnvBuilder(with_pip=False, system_site_packages=False).create(environment)
            python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            site = subprocess.check_output([str(python), "-I", "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"], text=True).strip()
            from pip._internal.cli.main import main
            with patch.object(tempfile, "tempdir", directory):
                status = main(["install", "--no-index", "--no-deps", "--no-compile", "--disable-pip-version-check",
                               "--target", site, *[str(p) for p in sorted((bundle / "wheels").glob("*.whl"))]])
            assert status == 0
            # Actual publisher data, copied like a user placing their downloaded dataset.
            shutil.copytree(native_data, bundle / "data/Who&When")
            config_path = bundle / "user_project/experiment.json"
            config = json.loads(config_path.read_text())
            config.update(method="random", output="../runs/user-first")
            config_path.write_text(json.dumps(config), encoding="utf-8")
            def execute(script, *args):
                result = subprocess.run([str(python), "-I", str(bundle / script), *map(str, args)],
                                        cwd=work, capture_output=True, text=True, timeout=60)
                if result.returncode:
                    raise RuntimeError(result.stdout + result.stderr)
                return result
            execute("user_project/run.py")
            output = bundle / "runs/user-first"
            assert len((output / "predictions.jsonl").read_text().splitlines()) == 5
            assert (output / "calls.jsonl").read_bytes() == b""
            prediction_hash = hashlib.sha256((output / "predictions.jsonl").read_bytes()).hexdigest()
            config["resume"] = True
            config_path.write_text(json.dumps(config), encoding="utf-8")
            execute("user_project/run.py")
            assert hashlib.sha256((output / "predictions.jsonl").read_bytes()).hexdigest() == prediction_hash
            execute("user_project/results.py", output, "--out", output / "export.csv")
            assert (output / "export.csv").exists()
            installed = json.loads(subprocess.check_output([str(python), "-I", "-c",
                "import easyattrib,easyattrib_echo,json;print(json.dumps([easyattrib.__file__,easyattrib_echo.__file__]))"], text=True))
            assert all(Path(p).is_relative_to(environment) for p in installed)
            # Confirm non-random setup requires user credentials/settings, not a mock fallback.
            config.update(method="a2p", output="../runs/unconfigured-a2p", resume=False)
            config_path.write_text(json.dumps(config), encoding="utf-8")
            invalid = subprocess.run([str(python), "-I", str(bundle / "user_project/run.py")], cwd=work,
                                     capture_output=True, text=True, timeout=30)
            assert invalid.returncode != 0 and "Fill in your model ID" in invalid.stderr
            assert not (bundle / "runs/unconfigured-a2p").exists()
            evidence = {"archive": archive_path.name, "sha256": hashlib.sha256(archive_path.read_bytes()).hexdigest(),
                        "clean_venv": True, "system_site_packages": False, "isolated_python": True,
                        "source_path_injection": False, "shipped_checksums_valid": True,
                        "dataset": "Who&When native JSON", "method": "random", "samples": 5,
                        "unchanged_predictions_after_resume": True, "offline_export": True,
                        "core_and_echo_imported_from_installed_environment": True,
                        "unconfigured_a2p_rejected": True, "model_requests": 0,
                        "note": "Actual installed user workflow; no injected pause or mock model inference. Live model verification deferred."}
    (ROOT / "verification/delivery.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    verify()
