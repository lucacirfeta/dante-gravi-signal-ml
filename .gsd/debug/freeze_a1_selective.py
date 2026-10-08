"""Print apply_patch input for new opt-in profiles; never writes files itself."""
import hashlib
import json
from pathlib import Path

from src.dante_workflow.a1_selective_inputs import SOURCES
from src.dante_workflow.calibration_recovery import sealed
from src.dante_workflow.schema import canonical_json_sha256

root = Path(__file__).resolve().parents[2]
pins = {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in SOURCES}
transport = sealed({
    "schema_version": 1,
    "transport_id": "a1-selective-native-contexts-v2",
    "scope": "APPROVED_A1_NATIVE_CONTEXTS_ONLY",
    "approval": "author_procedi_until_final_result_20261008",
    "catalogue_subdirectory": "a1_inputs_v1/catalogue",
    "catalogue_plan_sha256": "4173350d8f18a0cb0fb3cfef102304886a9983b6b5ee00eb0d465fdb609293de",
    "output_subdirectory": "a1_selective_inputs_v2/contexts",
    "whole_file_md5_verified": False,
    "fresh_replay": "all_contexts_exact_float64",
    "source_pins": pins,
    "operational": {"read_ahead_bytes": 1048576, "cache_bytes": 16777216, "max_bytes_per_frame_context": 33554432, "max_requests_per_frame_context": 128, "timeout_seconds": 30, "workers": 4, "request_attempts": 4, "retry_backoff_ms": 500, "retry_http_statuses": [408, 429, 500, 502, 503, 504]},
})
transport_path = "config/dante_a1_selective_transport_v2.json"
texts = {transport_path: json.dumps(transport, indent=2, sort_keys=True) + "\n"}
paths = {
    "a1_method": "config/dante_a1_reference_method_v1.json",
    "selective_transport": transport_path,
    "selective_worker": "src/dante_workflow/a1_selective_inputs.py",
    "selective_cli": "scripts/run_dante_a1_selective_inputs.py",
    "catalogue_worker": "src/dante_workflow/a1_inputs.py",
    "raw_reader": "src/dante_workflow/calibration_recovery.py",
    "transport": "src/dante_workflow/calibration_transport.py",
}
refs = {key: {"path": name, "sha256": hashlib.sha256(texts[name].encode() if name in texts else (root / name).read_bytes()).hexdigest()} for key, name in paths.items()}
stages = [{"name": "INPUT_ACQUIRE", "dependencies": [], "config_refs": list(paths), "required_inputs": ["external:repository", "external:raw_root", "external:cache_root", "external:pinned_catalogue"], "expected_outputs": ["a1_selective_context_replay_receipt"], "verifier_command": ["python", "scripts/run_dante_a1_selective_inputs.py", "--stage", "verify-selective"], "outcome_visibility": "INFRASTRUCTURE_ONLY", "resumability": "RESTART_SAME_CONTRACT"}]
graph = {"schema_version": 1, "profile_id": "a1-selective-inputs-v2", "observing_run": "O4a", "detectors": ["H1", "L1"], "adapter": "a1_selective_inputs", "stages": stages}
graph["contract_digest"] = canonical_json_sha256(graph)
graph_path = "config/graphs/dante_a1_selective_inputs_v2.json"
texts[graph_path] = json.dumps(graph, indent=2) + "\n"
workflow = {"schema_version": 2, "workflow_id": "dante-a1-selective-native-inputs-v2", "adapter": "a1_selective_inputs", "graph_profile": {"path": graph_path, "sha256": hashlib.sha256(texts[graph_path].encode()).hexdigest()}, "scientific_configs": refs, "stages": stages, "policies": {"scientific_configs_read_only": True, "new_run_on_contract_change": True, "resume_requires_identical_contract": True, "preserve_historical_runs": True, "hide_outcomes_until_verified": True, "verified_reports_only": True, "ui_worker_independent": True, "no_discovery_or_realtime_claim": True}}
workflow["contract_digest"] = canonical_json_sha256(workflow)
texts["config/dante_workflow_a1_selective_inputs_v2.json"] = json.dumps(workflow, indent=2) + "\n"
print("*** Begin Patch")
for name, text in texts.items():
    target = root / name
    if target.exists():
        print("*** Update File: " + name)
        print("@@")
        for line in target.read_text().splitlines():
            print("-" + line)
    else:
        print("*** Add File: " + name)
    for line in text.splitlines():
        print("+" + line)
print("*** End Patch")
