"""Workflow adapters for existing, independently verified DANTE engines."""

from .base import AdapterError, StageAdapter, StageCommand, WorkflowPaths
from .o4a_corrected import O4aCorrectedAdapter
from .a1_inputs import A1InputsAdapter
from .a1_selective_inputs import A1SelectiveInputsAdapter
from .a1_reference_preprocessing import A1ReferencePreprocessingAdapter
from .a1_veto_diagnostic import A1VetoDiagnosticAdapter
from .a1_selected_reference import A1SelectedReferenceAdapter
from .a1_selected_index import A1SelectedIndexAdapter
from .a1_calibration_inputs import A1CalibrationInputsAdapter
from .a1_calibration_resume_inputs import A1CalibrationResumeInputsAdapter
from ..schema import WorkflowSpec


def build_adapter(
    spec: WorkflowSpec, *, python_executable: str = "python"
) -> StageAdapter:
    """Dispatch only the contract's implemented adapter, never an O4a fallback."""

    if spec.adapter == "o4a_corrected":
        return O4aCorrectedAdapter(spec, python_executable=python_executable)
    if spec.adapter == "a1_native_inputs":
        return A1InputsAdapter(spec, python_executable=python_executable)
    if spec.adapter == "a1_selective_inputs":
        return A1SelectiveInputsAdapter(spec, python_executable=python_executable)
    if spec.adapter == "a1_reference_preprocessing":
        return A1ReferencePreprocessingAdapter(
            spec, python_executable=python_executable
        )
    if spec.adapter == "a1_veto_diagnostic":
        return A1VetoDiagnosticAdapter(spec, python_executable=python_executable)
    if spec.adapter == "a1_selected_reference":
        return A1SelectedReferenceAdapter(spec, python_executable=python_executable)
    if spec.adapter == "a1_selected_index":
        return A1SelectedIndexAdapter(spec, python_executable=python_executable)
    if spec.adapter == "a1_calibration_inputs":
        return A1CalibrationInputsAdapter(spec, python_executable=python_executable)
    if spec.adapter == "a1_calibration_resume_inputs":
        return A1CalibrationResumeInputsAdapter(spec, python_executable=python_executable)
    raise AdapterError(f"unsupported workflow adapter: {spec.adapter!r}")


__all__ = [
    "AdapterError",
    "O4aCorrectedAdapter",
    "StageAdapter",
    "StageCommand",
    "WorkflowPaths",
    "build_adapter",
]
