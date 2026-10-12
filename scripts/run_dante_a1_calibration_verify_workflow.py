"""Explicit common CLI for an independently recorded C1 verification-only attempt."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.dante_workflow.verify_inputs_workflow import main

if __name__ == "__main__":
    raise SystemExit(main())
