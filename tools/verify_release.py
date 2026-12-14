"""Verify the actual downloadable artifacts against current source and README."""

import argparse
import hashlib
import os
import subprocess
import sys
import tomllib
import zipfile
from email.parser import BytesParser
from pathlib import Path

from release_documents import PUBLIC_DOCUMENTS

ROOT = Path(__file__).resolve().parents[1]


def verify_wheel(wheel: Path, version: str) -> None:
    """Verify package files, metadata, and licenses against the source checkout."""
    expected = {
        path.relative_to(ROOT / "src").as_posix(): path.read_bytes()
        for package in (
            "easyattrib",
            "easyattrib_echo",
            "easyattrib_falat",
            "easyattrib_afa",
        )
        for path in (ROOT / "src" / package).rglob("*")
        if path.is_file() and path.suffix in {".py", ".json", ".typed", ".md", ".svg"}
    }
    with zipfile.ZipFile(wheel) as archive:
        actual = {
            name
            for name in archive.namelist()
            if name.startswith(
                (
                    "easyattrib/",
                    "easyattrib_echo/",
                    "easyattrib_falat/",
                    "easyattrib_afa/",
                )
            )
            and not name.endswith("/")
        }
        if actual != set(expected):
            raise ValueError(f"Wheel package contents differ: {actual ^ set(expected)}")
        for name, content in expected.items():
            if archive.read(name).replace(b"\r\n", b"\n") != content.replace(
                b"\r\n", b"\n"
            ):
                raise ValueError(f"Wheel has outdated source: {name}")
        metadata = BytesParser().parsebytes(
            archive.read(f"easyattrib-{version}.dist-info/METADATA")
        )
        if metadata["Version"] != version:
            raise ValueError("Wheel metadata version mismatch")
        for root_license in ("LICENSE", "THIRD_PARTY_NOTICES.txt"):
            path = ROOT / root_license
            name = f"easyattrib-{version}.dist-info/licenses/{root_license}"
            if archive.read(name).replace(b"\r\n", b"\n") != path.read_bytes().replace(
                b"\r\n", b"\n"
            ):
                raise ValueError(f"Missing or changed license: {root_license}")
        for path in (ROOT / "licenses").glob("*.txt"):
            name = f"easyattrib-{version}.dist-info/licenses/licenses/{path.name}"
            if archive.read(name).replace(b"\r\n", b"\n") != path.read_bytes().replace(
                b"\r\n", b"\n"
            ):
                raise ValueError(f"Missing or changed license: {path.name}")


def verify_release() -> None:
    """Verify the current release wheel, bundle, documentation, and checksums."""
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]["version"]
    tag = os.environ.get("GITHUB_REF", "")
    if tag.startswith("refs/tags/") and tag != f"refs/tags/v{version}":
        raise ValueError("Release tag must match the source version")
    directory = ROOT / "releases" / f"v{version}"
    wheel = directory / f"easyattrib-{version}-py3-none-any.whl"
    bundle = directory / f"easyattrib-{version}-delivery.zip"
    verify_wheel(wheel, version)
    expected_names = {wheel.name, bundle.name}
    recorded = {}
    for line in (directory / "SHA256SUMS.txt").read_text().splitlines():
        checksum, name = line.split("  ", 1)
        recorded[name] = checksum
    if set(recorded) != expected_names:
        raise ValueError(
            "Release checksums must cover exactly the wheel and delivery ZIP"
        )
    for name, checksum in recorded.items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != checksum:
            raise ValueError(f"Release checksum mismatch: {name}")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    if f"({wheel.relative_to(ROOT).as_posix()})" not in readme:
        raise ValueError("README does not link to the current release wheel")
    with zipfile.ZipFile(bundle) as archive:
        if archive.read(wheel.name) != wheel.read_bytes():
            raise ValueError("Delivery ZIP contains a different wheel")
        expected_files = {
            wheel.name,
            "INSTALL.txt",
            "WHEEL_SHA256.txt",
            *PUBLIC_DOCUMENTS,
            *(
                p.relative_to(ROOT).as_posix()
                for p in (ROOT / "licenses").glob("*.txt")
            ),
        }
        if set(archive.namelist()) != expected_files:
            raise ValueError("Delivery ZIP must contain only the public file manifest")
        for name in PUBLIC_DOCUMENTS:
            if archive.read(name).replace(b"\r\n", b"\n") != (
                ROOT / name
            ).read_bytes().replace(b"\r\n", b"\n"):
                raise ValueError(f"Delivery ZIP has outdated or missing file: {name}")
    print(
        "Verified release "
        f"{version}"
        ": exact source, metadata, licenses, "
        "checksums, ZIP and README links."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--install",
        action="store_true",
        help="Also install and test the exact downloadable wheel",
    )
    parser.add_argument(
        "--allow-index",
        action="store_true",
        help="Allow dependency downloads for installation checks",
    )
    parser.add_argument(
        "--development",
        action="store_true",
        help="Verify dist wheel against current source",
    )
    args = parser.parse_args()
    if args.development:
        if args.install:
            parser.error("Use verify_install.py for development installation checks")
        version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
            "project"
        ]["version"]
        verify_wheel(ROOT / "dist" / f"easyattrib-{version}-py3-none-any.whl", version)
        print(f"Verified development wheel {version}")
    else:
        verify_release()
    if args.install:
        version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
            "project"
        ]["version"]
        wheel = (
            ROOT / "releases" / f"v{version}" / f"easyattrib-{version}-py3-none-any.whl"
        )
        command = [
            sys.executable,
            "-B",
            str(ROOT / "tools/verify_install.py"),
            "--wheel",
            str(wheel),
            "--output",
            "verification/release-install.json",
        ]
        if args.allow_index:
            command.append("--allow-index")
        subprocess.run(command, cwd=ROOT, check=True)
