"""Install only the full EasyAttrib wheel and exercise its installed public API."""

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import tomllib

ROOT = Path(__file__).resolve().parents[1]
mkdir = os.mkdir


def inherited(path, mode=0o777, *, dir_fd=None):
    """Create a directory with inherited Windows access permissions."""
    return mkdir(path, 0o777, dir_fd=dir_fd)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="verification/install.json")
    parser.add_argument(
        "--wheel", help="Explicit wheel path for an isolated packaging check"
    )
    parser.add_argument(
        "--allow-index", action="store_true", help="Allow dependency downloads in CI"
    )
    args = parser.parse_args()
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    quickstart = (
        (ROOT / "README.md")
        .read_text(encoding="utf-8")
        .split("```python", 1)[1]
        .split("```", 1)[0]
    )
    with (
        patch("os.mkdir", inherited),
        tempfile.TemporaryDirectory(prefix="easyattrib-install-", dir=ROOT) as folder,
    ):
        target = Path(folder) / "site"
        from pip._internal.cli.main import main

        status = main(
            [
                "install",
                *(
                    []
                    if args.allow_index
                    else ["--no-index", "--find-links", str(ROOT / ".tools/wheels")]
                ),
                "--no-compile",
                "--disable-pip-version-check",
                "--target",
                str(target),
                args.wheel
                or str(ROOT / "dist" / f"easyattrib-{version}-py3-none-any.whl"),
            ]
        )
        if status:
            raise SystemExit(status)
        script = Path(__file__).with_name("wheel_smoke.py").resolve()
        completed = subprocess.run(
            [
                sys.executable,
                "-B",
                str(script),
                str(target),
                str(Path(folder) / "runs"),
                version,
                quickstart,
            ],
            cwd=folder,
            capture_output=True,
            text=True,
            check=True,
        )
        print(completed.stdout)
        evidence = ROOT / args.output
        evidence.parent.mkdir(parents=True, exist_ok=True)
        evidence.write_text(completed.stdout, encoding="utf-8")
