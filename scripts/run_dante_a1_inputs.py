"""A1 input worker for the explicit common workflow graph."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.dante_workflow.a1_inputs import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
