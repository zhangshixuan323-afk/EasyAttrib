from pathlib import Path

from easyattrib import status

if __name__ == "__main__":
    status(root=Path(__file__).with_name("runs"))
