"""Opt-in reduced population preprocessing, not index/scoring promotion."""

from .base import AdapterError, StageAdapter, StageCommand


class A1SelectedReferenceAdapter(StageAdapter):
    expected_paths = {
        "selection_job": "config/dante_a1_selected_reference_v1.json",
        "selected_worker": "src/dante_workflow/a1_selected_reference.py",
        "selected_cli": "scripts/run_dante_a1_selected_reference.py",
        "diagnostic_parent": "config/dante_workflow_a1_veto_diagnostic_v1.json",
    }

    def __init__(self, spec, *, python_executable="python"):
        super().__init__(spec, python_executable=python_executable)
        profile = spec.graph_profile
        if (
            spec.adapter != "a1_selected_reference"
            or profile is None
            or profile.profile_id != "a1-selected-reference-v1"
            or profile.observing_run != "O4a"
            or profile.detectors != ("H1", "L1")
            or tuple(s.name for s in spec.stages) != ("REFERENCE_PREPROCESS",)
            or set(spec.scientific_configs) != set(self.expected_paths)
            or any(
                spec.scientific_configs[k].path != v
                for k, v in self.expected_paths.items()
            )
            or spec.stage("REFERENCE_PREPROCESS").dependencies
            or set(spec.stage("REFERENCE_PREPROCESS").config_refs)
            != set(self.expected_paths)
        ):
            raise AdapterError("unsupported selected reference scope")

    def build_command(self, stage, action, paths):
        if stage != "REFERENCE_PREPROCESS" or action not in {"run", "verify"}:
            raise AdapterError("selected preprocessing cannot execute index/scoring")
        command = StageCommand(
            stage,
            action,
            (
                self.python_executable,
                "scripts/run_dante_a1_selected_reference.py",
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
