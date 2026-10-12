"""Scoped router for C1 preprocessing; historical routing untouched."""

from . import cli, orchestrator
from .adapters import build_adapter as historical_adapter
from .adapters.a1_calibration_preprocessing import A1CalibrationPreprocessingAdapter


def build_adapter(spec, *, python_executable="python"):
    if spec.adapter == "a1_calibration_preprocessing":
        return A1CalibrationPreprocessingAdapter(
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
