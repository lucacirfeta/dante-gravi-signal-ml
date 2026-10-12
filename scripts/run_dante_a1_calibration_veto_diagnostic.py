"""Explicit isolated C1 veto-only diagnostic, no production adapter promotion."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.dante_workflow.a1_calibration_veto_diagnostic import main

if __name__ == "__main__":
    raise SystemExit(main())
