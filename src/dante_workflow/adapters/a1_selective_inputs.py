"""Opt-in selective input adapter, distinct from full-original admission."""

from .base import AdapterError, StageAdapter, StageCommand


class A1SelectiveInputsAdapter(StageAdapter):
    observing_run = "O4a"
    detectors = ("H1", "L1")
    expected_paths = {
        "a1_method": "config/dante_a1_reference_method_v1.json",
        "selective_transport": "config/dante_a1_selective_transport_v2.json",
        "selective_worker": "src/dante_workflow/a1_selective_inputs.py",
        "selective_cli": "scripts/run_dante_a1_selective_inputs.py",
        "catalogue_worker": "src/dante_workflow/a1_inputs.py",
        "raw_reader": "src/dante_workflow/calibration_recovery.py",
        "transport": "src/dante_workflow/calibration_transport.py",
    }

    def __init__(self, spec, *, python_executable="python"):
        super().__init__(spec, python_executable=python_executable)
        profile = spec.graph_profile
        if (
            spec.adapter != "a1_selective_inputs"
            or profile is None
            or profile.profile_id != "a1-selective-inputs-v2"
            or profile.observing_run != self.observing_run
            or profile.detectors != self.detectors
            or tuple(s.name for s in spec.stages) != ("INPUT_ACQUIRE",)
            or set(spec.scientific_configs) != set(self.expected_paths)
            or any(
                spec.scientific_configs[k].path != v
                for k, v in self.expected_paths.items()
            )
        ):
            raise AdapterError("unsupported selective A1 input scope/bindings")
        stage = spec.stage("INPUT_ACQUIRE")
        if stage.dependencies or set(stage.config_refs) != set(self.expected_paths):
            raise AdapterError("selective input requires its pinned external catalogue")

    def build_command(self, stage, action, paths):
        if stage != "INPUT_ACQUIRE" or action not in {"run", "verify"}:
            raise AdapterError("unsupported selective A1 command")
        command = StageCommand(
            stage,
            action,
            (
                self.python_executable,
                "scripts/run_dante_a1_selective_inputs.py",
                "--stage",
                "acquire-selective" if action == "run" else "verify-selective",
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
        raise AdapterError("selective input-only profile has no index stage")

    def cohort_manifest_receipt_from_verifier(self, verifier_payload):
        raise AdapterError("selective input never adopts historical scientific outputs")
