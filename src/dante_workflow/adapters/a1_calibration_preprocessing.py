"""Opt-in C1 preprocessing only; calibration scoring remains a separate gate."""

from .base import AdapterError, StageAdapter, StageCommand


class A1CalibrationPreprocessingAdapter(StageAdapter):
    expected_paths = {
        "preprocessing_job": "config/dante_a1_calibration_preprocessing_v1.json",
        "preprocessing_worker": "src/dante_workflow/a1_calibration_preprocessing.py",
        "preprocessing_cli": "scripts/run_dante_a1_calibration_preprocessing.py",
        "input_parent": "config/dante_workflow_a1_calibration_verify_inputs_v1.json",
        "official_read_helpers": "src/dante_workflow/a1_reference_preprocessing.py",
        "official_method": "src/dante_workflow/a1_calibration_method.py",
        "preprocessing_adapter": "src/dante_workflow/adapters/a1_calibration_preprocessing.py",
        "preprocessing_router": "src/dante_workflow/calibration_preprocessing_workflow.py",
        "common_entry": "scripts/run_dante_a1_calibration_preprocessing_workflow.py",
    }

    def __init__(self, spec, *, python_executable="python"):
        super().__init__(spec, python_executable=python_executable)
        profile = spec.graph_profile
        if (
            spec.adapter != "a1_calibration_preprocessing"
            or profile is None
            or profile.profile_id != "a1-calibration-preprocessing-v1"
            or profile.observing_run != "O4a"
            or profile.detectors != ("H1", "L1")
            or tuple(s.name for s in spec.stages) != ("CALIBRATION_PREPROCESS",)
            or set(spec.scientific_configs) != set(self.expected_paths)
            or any(
                spec.scientific_configs[k].path != v
                for k, v in self.expected_paths.items()
            )
            or spec.stage("CALIBRATION_PREPROCESS").dependencies
            or set(spec.stage("CALIBRATION_PREPROCESS").config_refs)
            != set(self.expected_paths)
        ):
            raise AdapterError("unsupported selected reference scope")

    def build_command(self, stage, action, paths):
        if stage != "CALIBRATION_PREPROCESS" or action not in {"run", "verify"}:
            raise AdapterError("selected preprocessing cannot execute index/scoring")
        command = StageCommand(
            stage,
            action,
            (
                self.python_executable,
                "scripts/run_dante_a1_calibration_preprocessing.py",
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
        raise AdapterError("selected preprocessing has not built an index")

    def cohort_manifest_receipt_from_verifier(self, verifier_payload):
        raise AdapterError(
            "fresh selected preprocessing cannot adopt diagnostic images"
        )
