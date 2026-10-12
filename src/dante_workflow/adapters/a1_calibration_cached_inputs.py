"""Explicit fresh-attempt copy profile; old INPUT_ACQUIRE remains unchanged."""

from .a1_calibration_inputs import A1CalibrationInputsAdapter
from .base import AdapterError, StageAdapter, StageCommand


class A1CalibrationCachedInputsAdapter(A1CalibrationInputsAdapter):
    expected_paths = {
        **A1CalibrationInputsAdapter.expected_paths,
        "parent_workflow": "config/dante_workflow_a1_calibration_inputs_v1.json",
        "copy_worker": "src/dante_workflow/a1_calibration_resume_inputs.py",
        "native_reader": "src/dante_workflow/a1_selective_inputs.py",
        "cached_job": "config/dante_a1_calibration_cached_inputs_v1.json",
        "cached_transport": "src/dante_workflow/cached_native_transport.py",
        "cached_worker": "src/dante_workflow/a1_calibration_cached_inputs.py",
        "cached_cli": "scripts/run_dante_a1_calibration_cached_inputs.py",
        "cached_adapter": "src/dante_workflow/adapters/a1_calibration_cached_inputs.py",
        "adapter_dispatch": "src/dante_workflow/cached_inputs_workflow.py",
        "historical_dispatch": "src/dante_workflow/adapters/__init__.py",
        "common_cli": "src/dante_workflow/cli.py",
        "common_engine": "src/dante_workflow/orchestrator.py",
        "common_entry": "scripts/run_dante_a1_calibration_cached_workflow.py",
    }

    def __init__(self, spec, *, python_executable="python"):
        StageAdapter.__init__(self, spec, python_executable=python_executable)
        graph = spec.graph_profile
        if (
            spec.adapter != "a1_calibration_cached_inputs"
            or graph is None
            or graph.profile_id != "a1-calibration-cached-inputs-v1"
            or graph.observing_run != self.observing_run
            or graph.detectors != self.detectors
            or tuple(s.name for s in spec.stages) != ("INPUT_ACQUIRE",)
            or set(spec.scientific_configs) != set(self.expected_paths)
            or any(
                spec.scientific_configs[k].path != v
                for k, v in self.expected_paths.items()
            )
            or spec.stage("INPUT_ACQUIRE").dependencies
            or set(spec.stage("INPUT_ACQUIRE").config_refs) != set(self.expected_paths)
        ):
            raise AdapterError("unsupported cached-transport C1 input bindings")

    def build_command(self, stage, action, paths):
        if stage != "INPUT_ACQUIRE" or action not in {"run", "verify"}:
            raise AdapterError("cached-transport C1 profile cannot score or promote")
        command = StageCommand(
            stage,
            action,
            (
                self.python_executable,
                "scripts/run_dante_a1_calibration_cached_inputs.py",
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
