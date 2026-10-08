"""Explicit A1 input-only profile; does not promote the scientific engine."""

from .base import AdapterError, StageAdapter, StageCommand


class A1InputsAdapter(StageAdapter):
    observing_run = "O4a"
    detectors = ("H1", "L1")
    selectors = {
        "INPUT_CATALOG": ("catalogue", "verify-catalogue"),
        "INPUT_ACQUIRE": ("acquire", "verify-acquire"),
    }

    def __init__(self, spec, *, python_executable="python"):
        super().__init__(spec, python_executable=python_executable)
        expected_paths = {
            "a1_method": "config/dante_a1_reference_method_v1.json",
            "input_worker": "src/dante_workflow/a1_inputs.py",
            "input_cli": "scripts/run_dante_a1_inputs.py",
            "metadata_selector": "scripts/check_dante_o4a_transfer_metadata.py",
            "raw_reader": "src/dante_workflow/calibration_recovery.py",
            "transport": "src/dante_workflow/calibration_transport.py",
        }
        profile = spec.graph_profile
        if (
            spec.adapter != "a1_native_inputs"
            or profile is None
            or profile.profile_id != "a1-native-inputs-v1"
            or profile.observing_run != self.observing_run
            or profile.detectors != self.detectors
            or tuple(stage.name for stage in spec.stages) != tuple(self.selectors)
            or spec.topological_stage_names() != tuple(self.selectors)
            or set(spec.scientific_configs) != set(expected_paths)
        ):
            raise AdapterError("unsupported A1 input-only profile scope")
        if any(
            spec.scientific_configs[key].path != path
            for key, path in expected_paths.items()
        ):
            raise AdapterError("A1 input binding path differs from approved worker")
        catalog, acquire = (spec.stage(name) for name in self.selectors)
        if (
            catalog.dependencies
            or len(acquire.dependencies) != 1
            or acquire.dependencies[0].stage != catalog.name
            or acquire.dependencies[0].gate != "VERIFIED_STAGE"
            or any(
                set(stage.config_refs) != set(expected_paths)
                for stage in (catalog, acquire)
            )
        ):
            raise AdapterError(
                "A1 acquisition requires the complete verified catalogue binding"
            )

    def build_command(self, stage, action, paths):
        if stage not in self.selectors or action not in {"run", "verify"}:
            raise AdapterError("unsupported A1 input command")
        selector = self.selectors[stage][action == "verify"]
        command = StageCommand(
            stage,
            action,
            (
                self.python_executable,
                "scripts/run_dante_a1_inputs.py",
                "--stage",
                selector,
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
        raise AdapterError("input-only profile has no index stage")

    def cohort_manifest_receipt_from_verifier(self, verifier_payload):
        raise AdapterError(
            "input-only profile never adopts historical scientific cohort outputs"
        )
