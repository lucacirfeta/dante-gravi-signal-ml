"""Opt-in entry point delegates to unchanged common workflow CLI and engine."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.dante_workflow.cached_inputs_workflow import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main(default_repository_root=ROOT))
