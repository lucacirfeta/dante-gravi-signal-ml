param([Parameter(Mandatory=$true)][string]$Freeze, [switch]$Worker)
$ErrorActionPreference = 'Stop'
$repository = 'E:\dante_projects\dante-gravi-signal-ml'
$linuxRepository = '/mnt/e/dante_projects/dante-gravi-signal-ml'
$cache = '/home/atafe/dante_bench/a1_calibration_20261010/preprocessing_v1_20261012'
$raw = '/home/atafe/dante_bench/a1_calibration_20261010/inputs_v4_cached_20261012/a1_calibration_cached_inputs_v1/contexts'
$ledger = '/home/atafe/dante_bench/a1_calibration_20261010/preprocessing_workflow_v1_20261012'
$logs = 'E:\dante_cache\dante_workflow\a1_calibration_20261010\preprocessing_v1_20261012'
$python = '/home/atafe/miniconda/envs/dante_env/bin/python'
$wsl = Join-Path $env:SystemRoot 'System32\wsl.exe'
$config = 'config/dante_workflow_a1_calibration_preprocessing_v1.json'
function Log([string]$Message) {
    [IO.File]::AppendAllText((Join-Path $logs 'worker.supervisor.stdout.log'), [DateTime]::UtcNow.ToString('o') + ' ' + $Message + [Environment]::NewLine)
}
function Assert-Freeze {
    $head = & git -C $repository rev-parse HEAD
    if ($LASTEXITCODE -ne 0 -or $head -ne $Freeze) { throw 'Source freeze mismatch' }
    $changed = @(& git -C $repository diff --name-only HEAD --)
    if ($LASTEXITCODE -ne 0 -or $changed.Count -ne 0) { throw 'Tracked checkout changed' }
    $workflow = Get-Content -LiteralPath (Join-Path $repository $config) -Raw | ConvertFrom-Json
    foreach ($pin in $workflow.scientific_configs.PSObject.Properties) {
        if ((Get-FileHash -LiteralPath (Join-Path $repository $pin.Value.path) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $pin.Value.sha256) { throw ('Source/config pin mismatch: ' + $pin.Name) }
    }
}
function Invoke-Linux([string]$Label, [string[]]$Arguments) {
    $process = Start-Process -FilePath $wsl -ArgumentList $Arguments -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs ($Label + '.stdout.log')) -RedirectStandardError (Join-Path $logs ($Label + '.stderr.log'))
    [void]$process.Handle
    Log ($Label.ToUpperInvariant() + '_LAUNCHER_PID=' + $process.Id)
    $process.WaitForExit()
    $code = $process.ExitCode
    if ($null -eq $code) { throw ('Missing actual exit: ' + $Label) }
    Log ($Label.ToUpperInvariant() + '_EXIT_CODE=' + $code)
    return [int]$code
}
Assert-Freeze
if (-not $Worker) {
    if (Test-Path -LiteralPath $logs) { throw 'Immutable log namespace exists' }
    foreach ($path in @($cache, $ledger)) {
        & $wsl -d Ubuntu -- test ! -e $path
        if ($LASTEXITCODE -ne 0) { throw ('Fresh output namespace exists: ' + $path) }
    }
    $active = @(& $wsl -d Ubuntu -- ps -eo args | Select-String '^.*python.*(run_dante_workflow.py|run_dante_a1_calibration_preprocessing_workflow.py|run_dante_a1_calibration_inputs.py|run_dante_a1_calibration_resume_inputs.py|run_dante_a1_calibration_cached_inputs.py|run_dante_a1_calibration_verify_inputs.py|run_dante_a1_calibration_preprocessing.py).*a1_calibration_20261010')
    if ($LASTEXITCODE -ne 0 -or $active.Count -ne 0) { throw 'Duplicate controller cannot be excluded' }
    New-Item -ItemType Directory -Path $logs | Out-Null
    $archive = Join-Path $logs 'launcher.ps1'
    Copy-Item -LiteralPath $PSCommandPath -Destination $archive
    Log ('SOURCE_FREEZE=' + $Freeze + ' LAUNCHER_SHA256=' + (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant())
    $shell = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $command = '"' + $shell + '" -NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $archive + '" -Freeze ' + $Freeze + ' -Worker'
    $created = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine=$command; CurrentDirectory=$repository}
    Log ('CIM_RETURN_VALUE=' + $created.ReturnValue + ' SUPERVISOR_PID=' + $created.ProcessId)
    if ($created.ReturnValue -ne 0) { throw 'Supervisor launch failed' }
    @{status='LAUNCHED_NOT_VERIFIED'; supervisor_pid=$created.ProcessId; log_directory=$logs} | ConvertTo-Json
    exit 0
}
$claim = [IO.File]::Open((Join-Path $logs 'worker.claim'), [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
try {
    Log ('WORKER_PID=' + $PID + ' C1_ALL10000_OFFICIAL_PREPROCESSING_BLOCKING_VETO_NO_SCORE_NO_O4B')
    $base = @('-d','Ubuntu','--cd',$linuxRepository,'--','env','OMP_NUM_THREADS=1','OPENBLAS_NUM_THREADS=1','MKL_NUM_THREADS=1',$python,'-B','scripts/run_dante_a1_calibration_preprocessing_workflow.py')
    $common = @('--config',$config,'--repository-root',$linuxRepository,'--raw-root',$raw,'--cache-root',$cache,'--workflow-root',$ledger,'--worker-python',$python)
    if ((Invoke-Linux 'plan' ($base + @('plan') + $common)) -ne 0) { throw 'Common plan failed' }
    $plan = Get-Content -LiteralPath (Join-Path $logs 'plan.stdout.log') -Raw | ConvertFrom-Json
    if ($plan.run_key -notmatch '^[0-9a-f]{64}$') { throw 'Missing plan run key' }
    Log ('RUN_KEY=' + $plan.run_key)
    if ((Invoke-Linux 'worker' ($base + @('run','--through-stage','CALIBRATION_PREPROCESS') + $common + @('--expected-run-key',$plan.run_key))) -ne 0) { throw 'Preprocessing run/verifier failed; preserve all evidence, no retry' }
    $result = Get-Content -LiteralPath (Join-Path $logs 'worker.stdout.log') -Raw | ConvertFrom-Json
    if ($result.run_key -ne $plan.run_key -or @($result.results).Count -ne 1 -or $result.results[0].status -ne 'VERIFIED') { throw 'Common verified stage receipt absent' }
    Assert-Freeze
    Log 'COMMON_C1_PREPROCESSING_VERIFIED_NOT_CALIBRATION_SCORING'
    $testArgs = @('-d','Ubuntu','--cd',$linuxRepository,'--','env','OMP_NUM_THREADS=1','OPENBLAS_NUM_THREADS=1','MKL_NUM_THREADS=1',$python,'-B','-m','pytest','-q','tests/test_dante_a1_calibration_preprocessing.py','tests/test_dante_a1_calibration_verify_inputs.py','tests/test_dante_cached_native_transport_v2.py','tests/test_dante_a1_calibration_method.py','tests/test_dante_a1_calibration_inputs.py','tests/test_dante_a1_calibration_resume_inputs.py','tests/test_dante_a1_calibration_cached_inputs.py','tests/test_dante_cached_native_transport.py','tests/test_dante_a1_selected_index.py','tests/test_dante_o4a_corrected_native_index.py::test_native_index_contract_rejects_clustering_drift','tests/test_dante_o4a_corrected_native_index.py::test_source_registry_is_detector_ledger_bound','tests/test_dante_o4a_corrected_native_index.py::test_ledger_context_reader_uses_exact_declared_slice','tests/test_dante_o4a_corrected_native_index.py::test_frozen_minibatch_clustering_is_deterministic_and_normalized','tests/test_dante_a1_selected_reference.py','tests/test_dante_a1_veto_diagnostic.py','tests/test_dante_a1_reference_preprocessing.py','tests/test_dante_a1_selective_inputs.py','tests/test_dante_a1_inputs.py','tests/test_dante_a1_reference_method.py','tests/test_dante_a1_inputs_adapter.py','tests/test_dante_workflow_schema_v2.py','tests/test_dante_workflow_schema.py','tests/test_dante_workflow_orchestrator.py','tests/test_dante_workflow_cli.py','--tb=short')
    if ((Invoke-Linux 'postrun_tests' $testArgs) -ne 0) { throw 'Post-run regression failure; no next stage' }
    Assert-Freeze
    Log 'COMPLETE_VERIFIED_C1_PREPROCESSING_AND_POSTRUN_TESTS_NO_SCORE_OR_THRESHOLD_PASS'
    exit 0
} catch {
    Log ('STOP_PRESERVE_EVIDENCE=' + $_.Exception.ToString())
    exit 1
} finally {
    $claim.Dispose()
}
