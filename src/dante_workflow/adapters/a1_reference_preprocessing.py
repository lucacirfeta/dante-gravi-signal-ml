"""Opt-in official A1 preprocessing; no encoder/index/calibration promotion."""

from .base import AdapterError, StageAdapter, StageCommand


class A1ReferencePreprocessingAdapter(StageAdapter):
    observing_run = "O4a"
    detectors = ("H1", "L1")
    expected_paths = {
        "a1_method": "config/dante_a1_reference_method_v1.json",
        "preprocessing_job": "config/dante_a1_reference_preprocessing_v1.json",
        "method_worker": "src/dante_workflow/a1_reference_method.py",
        "preprocessing_worker": "src/dante_workflow/a1_reference_preprocessing.py",
        "preprocessing_cli": "scripts/run_dante_a1_reference_preprocessing.py",
        "identity_reader": "src/dante_workflow/a1_inputs.py",
        "sealed_io": "src/dante_workflow/calibration_recovery.py",
    }

    def __init__(self, spec, *, python_executable="python"):
        super().__init__(spec, python_executable=python_executable)
        profile = spec.graph_profile
        if (
            spec.adapter != "a1_reference_preprocessing"
            or profile is None
            or profile.profile_id != "a1-reference-preprocessing-v1"
            or profile.observing_run != self.observing_run
            or profile.detectors != self.detectors
            or tuple(s.name for s in spec.stages) != ("REFERENCE_PREPROCESS",)
            or set(spec.scientific_configs) != set(self.expected_paths)
            or any(
                spec.scientific_configs[k].path != v
                for k, v in self.expected_paths.items()
            )
        ):
            raise AdapterError("unsupported A1 reference preprocessing scope")
        stage = spec.stage("REFERENCE_PREPROCESS")
        if stage.dependencies or set(stage.config_refs) != set(self.expected_paths):
            raise AdapterError(
                "A1 preprocessing requires pinned verified external inputs"
            )

    def build_command(self, stage, action, paths):
        if stage != "REFERENCE_PREPROCESS" or action not in {"run", "verify"}:
            raise AdapterError("unsupported A1 reference preprocessing command")
        command = StageCommand(
            stage,
            action,
            (
                self.python_executable,
                "scripts/run_dante_a1_reference_preprocessing.py",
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
        raise AdapterError("A1 preprocessing has not built an index")

    def cohort_manifest_receipt_from_verifier(self, verifier_payload):
        raise AdapterError("A1 preprocessing never adopts historical scientific arrays")
