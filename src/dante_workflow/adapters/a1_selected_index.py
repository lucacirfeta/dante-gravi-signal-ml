"""Opt-in isolated INDEX, no calibration/evaluation/default promotion."""

from .base import AdapterError, StageAdapter, StageCommand


class A1SelectedIndexAdapter(StageAdapter):
    expected_paths = {
        "index_job": "config/dante_a1_selected_index_v1.json",
        "index_worker": "src/dante_workflow/a1_selected_index.py",
        "index_cli": "scripts/run_dante_a1_selected_index.py",
        "preprocessing_parent": "config/dante_workflow_a1_selected_reference_v1.json",
    }

    def __init__(self, spec, *, python_executable="python"):
        super().__init__(spec, python_executable=python_executable)
        profile = spec.graph_profile
        if (
            spec.adapter != "a1_selected_index"
            or profile is None
            or profile.profile_id != "a1-selected-index-v1"
            or profile.observing_run != "O4a"
            or profile.detectors != ("H1", "L1")
            or tuple(s.name for s in spec.stages) != ("REFERENCE_INDEX",)
            or set(spec.scientific_configs) != set(self.expected_paths)
            or any(
                spec.scientific_configs[k].path != v
                for k, v in self.expected_paths.items()
            )
            or spec.stage("REFERENCE_INDEX").dependencies
            or set(spec.stage("REFERENCE_INDEX").config_refs)
            != set(self.expected_paths)
        ):
            raise AdapterError("unsupported selected index scope")

    def build_command(self, stage, action, paths):
        if stage != "REFERENCE_INDEX" or action not in {"run", "verify"}:
            raise AdapterError("selected index cannot calibrate/score/promote")
        command = StageCommand(
            stage,
            action,
            (
                self.python_executable,
                "scripts/run_dante_a1_selected_index.py",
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

    def cohort_manifest_receipt_from_verifier(self, verifier_payload):
        raise AdapterError("selected index requires its fresh executed run/verifier")

    def index_window_manifest_receipt(self, cohort_ledger):
        raise AdapterError(
            "selected index has no approved calibration/evaluation contract"
        )
