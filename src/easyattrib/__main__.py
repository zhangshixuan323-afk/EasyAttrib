"""Support ``python -m easyattrib`` with the same entry point as ``easyattrib``."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
