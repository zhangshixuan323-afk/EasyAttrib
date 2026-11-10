"""Build the complete EasyAttrib wheel, including ECHO, without network."""

import os
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
mkdir = os.mkdir


def inherited(path, mode=0o777, *, dir_fd=None):
    """Create a directory with inherited Windows access permissions."""
    return mkdir(path, 0o777, dir_fd=dir_fd)


if __name__ == "__main__":
    from setuptools.build_meta import build_wheel

    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    with patch("os.mkdir", inherited):
        os.chdir(ROOT)
        print(build_wheel(str(dist)))
