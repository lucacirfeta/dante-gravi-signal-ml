"""Explicit scoped router; common CLI/engine and historical dispatcher intact.

Only this opt-in entry point supports the new adapter. All execution receipts,
source gates, leases, runners and verifier lifecycle belong to the frozen common
engine. Router injection is process-local, bounded by main(), restored on exit.
"""

from . import cli, orchestrator
from .adapters import build_adapter as historical_adapter
from .adapters.a1_calibration_cached_inputs import A1CalibrationCachedInputsAdapter


def build_adapter(spec, *, python_executable="python"):
    if spec.adapter == "a1_calibration_cached_inputs":
        return A1CalibrationCachedInputsAdapter(
            spec, python_executable=python_executable
        )
    return historical_adapter(spec, python_executable=python_executable)


def main(argv=None, **kwargs):
    old_cli, old_engine = cli.build_adapter, orchestrator.build_adapter
    try:
        cli.build_adapter = orchestrator.build_adapter = build_adapter
        return cli.main(argv, **kwargs)
    finally:
        cli.build_adapter, orchestrator.build_adapter = old_cli, old_engine
