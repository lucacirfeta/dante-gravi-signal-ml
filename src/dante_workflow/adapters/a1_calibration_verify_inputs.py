"""Explicit common adopt-verified profile for existing C1 native inputs."""

from .a1_calibration_cached_inputs import A1CalibrationCachedInputsAdapter
from .base import AdapterError, StageAdapter, StageCommand


class A1CalibrationVerifyInputsAdapter(A1CalibrationCachedInputsAdapter):
    expected_paths = {
        **A1CalibrationCachedInputsAdapter.expected_paths,
        "retained_workflow": "config/dante_workflow_a1_calibration_cached_inputs_v1.json",
        "verify_job": "config/dante_a1_calibration_verify_inputs_v1.json",
        "verify_worker": "src/dante_workflow/a1_calibration_verify_inputs.py",
        "corrected_transport": "src/dante_workflow/cached_native_transport_v2.py",
        "verify_cli": "scripts/run_dante_a1_calibration_verify_inputs.py",
        "verify_adapter": "src/dante_workflow/adapters/a1_calibration_verify_inputs.py",
        "verify_dispatch": "src/dante_workflow/verify_inputs_workflow.py",
        "verify_common_entry": "scripts/run_dante_a1_calibration_verify_workflow.py",
    }

    def __init__(self, spec, *, python_executable="python"):
        StageAdapter.__init__(self, spec, python_executable=python_executable)
        g = spec.graph_profile
        if (
            spec.adapter != "a1_calibration_verify_inputs"
            or g is None
            or g.profile_id != "a1-calibration-verify-inputs-v1"
            or g.observing_run != self.observing_run
            or g.detectors != self.detectors
            or tuple(s.name for s in spec.stages) != ("INPUT_ACQUIRE",)
            or set(spec.scientific_configs) != set(self.expected_paths)
            or any(
                spec.scientific_configs[k].path != v
                for k, v in self.expected_paths.items()
            )
            or spec.stage("INPUT_ACQUIRE").dependencies
            or set(spec.stage("INPUT_ACQUIRE").config_refs) != set(self.expected_paths)
        ):
            raise AdapterError("unsupported verification-only C1 bindings")

    def build_command(self, stage, action, paths):
        if stage != "INPUT_ACQUIRE" or action not in {"run", "verify"}:
            raise AdapterError("verification-only C1 profile cannot score or promote")
        command = StageCommand(
            stage,
            action,
            (
                self.python_executable,
                "scripts/run_dante_a1_calibration_verify_inputs.py",
                "--stage",
                action,
                "--repository-root",
                str(paths.repository_root),
                "--raw-root",
                str(paths.raw_root),
                "--cache-root",
                str(paths.cache_root),
            ),
            paths.repository_root,
            self.scientific_digests_for_stage(stage),
        )
        if action == "verify":
            self.assert_verify_command_matches_contract(command)
        return command
