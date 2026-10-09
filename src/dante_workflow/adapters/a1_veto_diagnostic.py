"""Explicit diagnostic-only profile, separate from veto-fail reference."""

from .base import AdapterError, StageAdapter, StageCommand


class A1VetoDiagnosticAdapter(StageAdapter):
    observing_run = "O4a"
    detectors = ("H1", "L1")
    expected_paths = {
        "diagnostic_job": "config/dante_a1_veto_diagnostic_v1.json",
        "diagnostic_worker": "src/dante_workflow/a1_veto_diagnostic.py",
        "diagnostic_cli": "scripts/run_dante_a1_veto_diagnostic.py",
        "reference_parent": "config/dante_workflow_a1_reference_preprocessing_v1.json",
    }

    def __init__(self, spec, *, python_executable="python"):
        super().__init__(spec, python_executable=python_executable)
        profile = spec.graph_profile
        if (
            spec.adapter != "a1_veto_diagnostic"
            or profile is None
            or profile.profile_id != "a1-veto-diagnostic-v1"
            or profile.observing_run != self.observing_run
            or profile.detectors != self.detectors
            or tuple(s.name for s in spec.stages) != ("VETO_DIAGNOSTIC",)
            or set(spec.scientific_configs) != set(self.expected_paths)
            or any(
                spec.scientific_configs[k].path != v
                for k, v in self.expected_paths.items()
            )
            or spec.stage("VETO_DIAGNOSTIC").dependencies
            or set(spec.stage("VETO_DIAGNOSTIC").config_refs)
            != set(self.expected_paths)
        ):
            raise AdapterError("unsupported diagnostic-only scope")

    def build_command(self, stage, action, paths):
        if stage != "VETO_DIAGNOSTIC" or action not in {"run", "verify"}:
            raise AdapterError("diagnostic cannot run scientific reference/index")
        command = StageCommand(
            stage,
            action,
            (
                self.python_executable,
                "scripts/run_dante_a1_veto_diagnostic.py",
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
        raise AdapterError("diagnostic images are not a qualified reference")

    def cohort_manifest_receipt_from_verifier(self, verifier_payload):
        raise AdapterError(
            "diagnostic arm never promotes historical scientific outputs"
        )
