"""Package a complete wheel and public manuals, without local records or user data."""

import argparse
import hashlib
import shutil
import zipfile
from pathlib import Path

import tomllib

ROOT = Path(__file__).resolve().parents[1]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace artifacts during pre-publication review only",
    )
    args = parser.parse_args()
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]["version"]
    source = ROOT / "dist" / f"easyattrib-{version}-py3-none-any.whl"
    from verify_release import verify_wheel

    verify_wheel(source, version)
    target = ROOT / "releases" / f"v{version}"
    target.mkdir(parents=True, exist_ok=args.replace)
    wheel = target / source.name
    shutil.copyfile(source, wheel)
    bundle = target / f"easyattrib-{version}-delivery.zip"
    documents = [ROOT / "README.md", ROOT / "THIRD_PARTY_NOTICES.txt"]
    documents += [
        ROOT / "docs" / name
        for name in (
            "user-guide.zh.md",
            "user-guide.en.md",
            "api-reference.md",
            "developer-reference.md",
            "extensions.md",
            "research-workflow.md",
            "release-notes.md",
        )
    ]
    documents += sorted((ROOT / "licenses").glob("*.txt"))
    documents += sorted((ROOT / "configs/recipes").glob("*.json"))
    documents += [
        ROOT / "tools/run_benchmark.py",
        ROOT / "examples/quickstart.py",
        ROOT / "examples/research_workflow.py",
    ]
    with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(wheel, wheel.name)
        for path in documents:
            archive.write(path, path.relative_to(ROOT).as_posix())
        archive.writestr(
            "INSTALL.txt",
            f"Python 3.11+\npython -m pip install {wheel.name}\n"
            "Pip installs declared dependencies. ECHO is already included.\n"
            "Start with docs/user-guide.zh.md or docs/user-guide.en.md.\n"
            "You create your own experiment files; no repository clone is required.\n",
        )
        archive.writestr(
            "WHEEL_SHA256.txt",
            hashlib.sha256(wheel.read_bytes()).hexdigest() + "  " + wheel.name + "\n",
        )
    (target / "SHA256SUMS.txt").write_text(
        "".join(
            hashlib.sha256(p.read_bytes()).hexdigest() + "  " + p.name + "\n"
            for p in (wheel, bundle)
        ),
        encoding="ascii",
    )
    print(target)
