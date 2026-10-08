"""Isolated import/resource diagnostics, never scientific execution readiness."""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Any

_MARKER = "DANTE_RUNTIME_DIAGNOSTIC_JSON="
_CORE_MODULES = (
    "src.core.data_loader",
    "src.core.preprocessor",
    "src.core.patch_producer",
    "src.core.encoder",
    "src.core.patch_scorer",
)

# The worker imports the explicit source checkout, not inherited PYTHONPATH.
# It never constructs producers/scorers, calls fetch/read or loads a model/index.
_PROBE_CODE = r"""
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sys

sys.dont_write_bytecode = True
root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
names = json.loads(sys.argv[2])
imports = {}
blockers = []
for name in names:
    try:
        module = importlib.import_module(name)
        origin = Path(module.__file__).resolve()
        expected = (root / (name.replace('.', '/') + '.py')).resolve()
        if origin != expected:
            raise RuntimeError('scientific import origin differs from selected checkout')
        imports[name] = {'status': 'IMPORTED', 'origin': str(origin)}
    except Exception as exc:
        imports[name] = {'status': 'FAILED', 'error_type': type(exc).__name__,
                         'error': str(exc)}
        blockers.append('IMPORT_FAILED:' + name)
packages = {}
for name in ('numpy', 'scipy', 'gwpy', 'h5py', 'astropy', 'matplotlib',
             'Pillow', 'torch', 'torchvision', 'PyYAML', 'tqdm'):
    try:
        packages[name] = importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        packages[name] = None
resources = {'cpu_count': os.cpu_count(),
             'cpu_affinity_count': len(os.sched_getaffinity(0))
             if hasattr(os, 'sched_getaffinity') else None,
             'thread_environment': {name: os.environ.get(name) for name in
                 ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS')}}
try:
    import torch
    available = torch.cuda.is_available()
    resources['torch'] = {
        'version': torch.__version__, 'num_threads': torch.get_num_threads(),
        'num_interop_threads': torch.get_num_interop_threads(),
        'cuda_available': available, 'cuda_runtime': torch.version.cuda,
        'devices': [{'index': index, 'name': torch.cuda.get_device_name(index),
                     'capability': list(torch.cuda.get_device_capability(index))}
                    for index in range(torch.cuda.device_count())] if available else []}
except Exception as exc:
    resources['torch'] = {'error_type': type(exc).__name__, 'error': str(exc)}
    blockers.append('TORCH_RESOURCE_PROBE_FAILED')
result = {'imports': imports, 'packages': packages, 'resources': resources,
          'python': {'executable': sys.executable, 'version': platform.python_version()},
          'operating_system': platform.system(), 'blockers': blockers}
print('DANTE_RUNTIME_DIAGNOSTIC_JSON=' + json.dumps(result, sort_keys=True))
"""


def run_probe(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess:
    """Injectable subprocess boundary; controller imports no scientific libraries."""
    return subprocess.run(command, **kwargs)


def inspect_scientific_runtime(
    *,
    repository_root: Path,
    worker_python: str | None = None,
    timeout_seconds: float = 30,
) -> dict[str, Any]:
    """Observe imports/resources only, without creating a workflow or tuning it."""
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ValueError("diagnostic timeout must be positive and finite")
    root = Path(repository_root).resolve()
    interpreter = worker_python or sys.executable
    result: dict[str, Any] = {
        "schema_version": 1,
        "scope": "ENGINE_IMPORTS_AND_RESOURCES_ONLY_NOT_SCIENTIFIC_QUALIFICATION",
        "status": "BLOCKED_ENGINE_IMPORT_DIAGNOSTIC",
        "scientific_execution_ready": False,
        "repository_root": str(root),
        "requested_worker_python": interpreter,
        "source_sha256": {},
        "blockers": [],
    }
    for name in _CORE_MODULES:
        path = root / (name.replace(".", "/") + ".py")
        if not path.is_file():
            result["blockers"].append(f"MISSING_CORE_SOURCE:{name}")
        else:
            result["source_sha256"][name] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
    if not (root / "config.yaml").is_file():
        result["blockers"].append("MISSING_CORE_CONFIG_YAML")
    if result["blockers"]:
        return result
    try:
        # Import-time library caches belong here, never in the user's run/output.
        with tempfile.TemporaryDirectory(prefix="dante-runtime-doctor-") as directory:
            environment = os.environ.copy()
            environment["MPLCONFIGDIR"] = str(Path(directory) / "matplotlib")
            environment["XDG_CACHE_HOME"] = str(Path(directory) / "cache")
            completed = run_probe(
                [
                    interpreter,
                    "-I",
                    "-c",
                    _PROBE_CODE,
                    str(root),
                    json.dumps(_CORE_MODULES),
                ],
                cwd=directory,
                env=environment,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=timeout_seconds,
                check=False,
            )
    except subprocess.TimeoutExpired:
        result["blockers"].append("RUNTIME_PROBE_TIMEOUT")
        return result
    except OSError as exc:
        result["blockers"].append("WORKER_PYTHON_LAUNCH_FAILED")
        result["error"] = str(exc)
        return result
    result["worker_exit_code"] = completed.returncode
    result["worker_stderr"] = completed.stderr[-8192:]
    records = [
        line[len(_MARKER) :]
        for line in completed.stdout.splitlines()
        if line.startswith(_MARKER)
    ]
    if completed.returncode != 0 or len(records) != 1:
        result["blockers"].append("RUNTIME_PROBE_FAILED")
        result["worker_stdout"] = completed.stdout[-8192:]
        return result
    try:
        observation = json.loads(records[0])
        if not isinstance(observation, dict) or not isinstance(
            observation.get("blockers"), list
        ):
            raise ValueError("invalid diagnostic observation")
        if set(observation.get("imports", {})) != set(_CORE_MODULES):
            raise ValueError("incomplete scientific import observation")
        for name, imported in observation["imports"].items():
            expected = (root / (name.replace(".", "/") + ".py")).resolve()
            if imported.get("status") == "IMPORTED":
                if Path(imported.get("origin", "")).resolve() != expected:
                    raise ValueError("scientific import origin mismatch")
            else:
                if f"IMPORT_FAILED:{name}" not in observation["blockers"]:
                    raise ValueError("failed scientific import without blocker")
    except (ValueError, TypeError, AttributeError) as exc:
        result["blockers"].append("INVALID_RUNTIME_PROBE_OUTPUT")
        result["error"] = str(exc)
        return result
    result["observation"] = observation
    result["blockers"].extend(observation["blockers"])
    for name, before in result["source_sha256"].items():
        path = root / (name.replace(".", "/") + ".py")
        if (
            not path.is_file()
            or hashlib.sha256(path.read_bytes()).hexdigest() != before
        ):
            result["blockers"].append(f"CORE_SOURCE_CHANGED_DURING_PROBE:{name}")
    if not result["blockers"]:
        result["status"] = "PASS_ENGINE_IMPORT_DIAGNOSTIC_ONLY"
    return result
