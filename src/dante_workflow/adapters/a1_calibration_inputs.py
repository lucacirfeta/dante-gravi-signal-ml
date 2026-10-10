"""Opt-in C1 calibration inputs; never promote reference or score science."""

from .base import AdapterError, StageAdapter, StageCommand


class A1CalibrationInputsAdapter(StageAdapter):
    observing_run = "O4a"
    detectors = ("H1", "L1")
    expected_paths = {
        "input_job": "config/dante_a1_calibration_inputs_v1.json",
        "input_worker": "src/dante_workflow/a1_calibration_inputs.py",
        "input_cli": "scripts/run_dante_a1_calibration_inputs.py",
        "method_worker": "src/dante_workflow/a1_calibration_method.py",
        "method": "config/dante_a1_calibration_method_v1.json",
    }

    def __init__(self, spec, *, python_executable="python"):
        super().__init__(spec, python_executable=python_executable)
        graph = spec.graph_profile
        if (
            spec.adapter != "a1_calibration_inputs"
            or graph is None
            or graph.profile_id != "a1-calibration-inputs-v1"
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
            raise AdapterError("unsupported C1 input bindings")

    def build_command(self, stage, action, paths):
        if stage != "INPUT_ACQUIRE" or action not in {"run", "verify"}:
            raise AdapterError("C1 input profile cannot score or promote")
        command = StageCommand(
            stage,
            action,
            (
                self.python_executable,
                "scripts/run_dante_a1_calibration_inputs.py",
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

    def index_window_manifest_receipt(self, cohort_ledger):
        raise AdapterError("C1 inputs do not create an index")

    def cohort_manifest_receipt_from_verifier(self, verifier_payload):
        raise AdapterError("C1 inputs do not adopt old scientific outputs")
