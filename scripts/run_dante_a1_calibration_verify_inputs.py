"""Explicit verification-only entry, no acquisition or scientific calibration."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.dante_workflow.a1_calibration_verify_inputs import main

if __name__ == "__main__":
    raise SystemExit(main())
