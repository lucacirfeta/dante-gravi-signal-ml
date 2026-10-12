"""Scoped router for verification-only recovery; historical routing untouched."""

from . import cli, orchestrator
from .adapters import build_adapter as historical_adapter
from .adapters.a1_calibration_verify_inputs import A1CalibrationVerifyInputsAdapter


def build_adapter(spec, *, python_executable="python"):
    if spec.adapter == "a1_calibration_verify_inputs":
        return A1CalibrationVerifyInputsAdapter(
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
