"""Run offline tests; inherit Windows ACLs for temporary directories."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
for fallback in (ROOT / ".tools", ROOT / ".tools/review-dev"):
    if fallback.is_dir() and str(fallback) not in sys.path:
        sys.path.append(str(fallback))
mkdir = os.mkdir


def inherited_mkdir(path, mode=0o777, *, dir_fd=None):
    """Create a temporary directory with inherited Windows permissions."""
    return mkdir(path, 0o777, dir_fd=dir_fd)


if __name__ == "__main__":
    with (
        patch("os.mkdir", inherited_mkdir),
        tempfile.TemporaryDirectory(prefix="easyattrib-tests-", dir=ROOT) as folder,
        patch.object(tempfile, "tempdir", folder),
        patch(
            "socket.socket.connect",
            side_effect=AssertionError("Tests cannot use network"),
        ),
    ):
        result = unittest.TextTestRunner(verbosity=2).run(
            unittest.defaultTestLoader.discover(str(ROOT / "tests"))
        )
    sys.exit(not result.wasSuccessful())
