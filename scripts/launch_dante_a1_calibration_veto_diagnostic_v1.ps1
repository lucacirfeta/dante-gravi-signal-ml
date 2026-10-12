param([Parameter(Mandatory=$true)][string]$Freeze, [switch]$Worker)
$ErrorActionPreference = 'Stop'
$repository = 'E:\dante_projects\dante-gravi-signal-ml'
$linuxRepository = '/mnt/e/dante_projects/dante-gravi-signal-ml'
$cache = '/home/atafe/dante_bench/a1_calibration_20261010/veto_diagnostic_v1_20261013'
$raw = '/home/atafe/dante_bench/a1_calibration_20261010/inputs_v4_cached_20261012/a1_calibration_cached_inputs_v1/contexts'
$logs = 'E:\dante_cache\dante_workflow\a1_calibration_20261010\veto_diagnostic_v1_20261013'
$python = '/home/atafe/miniconda/envs/dante_env/bin/python'
$wsl = Join-Path $env:SystemRoot 'System32\wsl.exe'
$config = 'config/dante_a1_calibration_veto_diagnostic_v1.json'
function Log([string]$Message) {
    [IO.File]::AppendAllText((Join-Path $logs 'worker.supervisor.stdout.log'), [DateTime]::UtcNow.ToString('o') + ' ' + $Message + [Environment]::NewLine)
}
function Assert-Freeze {
    $head = & git -C $repository rev-parse HEAD
    if ($LASTEXITCODE -ne 0 -or $head -ne $Freeze) { throw 'Source freeze mismatch' }
    $changed = @(& git -C $repository diff --name-only HEAD --)
    if ($LASTEXITCODE -ne 0 -or $changed.Count -ne 0) { throw 'Tracked checkout changed' }
    $job = Get-Content -LiteralPath (Join-Path $repository $config) -Raw | ConvertFrom-Json
    foreach ($pin in $job.source_pins.PSObject.Properties) {
        if ((Get-FileHash -LiteralPath (Join-Path $repository $pin.Name) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $pin.Value.sha256) { throw ('Diagnostic source pin mismatch: ' + $pin.Name) }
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
    & $wsl -d Ubuntu -- test ! -e $cache
    if ($LASTEXITCODE -ne 0) { throw 'Fresh output namespace exists' }
    $active = @(& $wsl -d Ubuntu -- ps -eo args | Select-String '^.*python.*(run_dante_a1_calibration_preprocessing|run_dante_a1_calibration_veto_diagnostic).*a1_calibration_20261010')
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
    Log ('WORKER_PID=' + $PID + ' ALL10000_VETO_ONLY_NO_Q_NO_SCORE_NO_EXCLUSIONS_NO_PROMOTION')
    $base = @('-d','Ubuntu','--cd',$linuxRepository,'--','env','OMP_NUM_THREADS=1','OPENBLAS_NUM_THREADS=1','MKL_NUM_THREADS=1',$python,'-B','scripts/run_dante_a1_calibration_veto_diagnostic.py')
    $common = @('--repository-root',$linuxRepository,'--raw-root',$raw,'--cache-root',$cache)
    if ((Invoke-Linux 'run' ($base + @('--stage','run') + $common)) -ne 0) { throw 'Diagnostic run failed; preserve evidence, no retry' }
    $run = Get-Content -LiteralPath (Join-Path $logs 'run.stdout.log') -Raw | ConvertFrom-Json
    $job = Get-Content -LiteralPath (Join-Path $repository $config) -Raw | ConvertFrom-Json
    if ($run.status -ne 'PASS_COMPLETE_C1_VETO_ONLY_DIAGNOSTIC' -or $run.identities -ne $job.identities -or $run.job_digest -ne $job.digest) { throw 'Diagnostic run proof missing' }
    Assert-Freeze
    if ((Invoke-Linux 'verify' ($base + @('--stage','verify') + $common)) -ne 0) { throw 'Diagnostic verifier failed; preserve evidence, no retry' }
    $verify = Get-Content -LiteralPath (Join-Path $logs 'verify.stdout.log') -Raw | ConvertFrom-Json
    if ($verify.status -ne 'PASS_VERIFIED_C1_VETO_ONLY_DIAGNOSTIC' -or $verify.identities -ne $job.identities -or $verify.job_digest -ne $job.digest -or $verify.population_manifest_digest -ne $run.population_manifest_digest) { throw 'Diagnostic verification proof missing' }
    foreach ($detector in $job.counts_by_detector.PSObject.Properties.Name) {
        if ($verify.veto_rejected_by_detector.$detector -ne $run.veto_rejected_by_detector.$detector) { throw 'Veto count replay differs' }
    }
    Assert-Freeze
    $testArgs = @('-d','Ubuntu','--cd',$linuxRepository,'--','env','OMP_NUM_THREADS=1','OPENBLAS_NUM_THREADS=1','MKL_NUM_THREADS=1',$python,'-B','-m','pytest','-q','tests/test_dante_a1_calibration_veto_diagnostic.py','tests/test_dante_a1_calibration_preprocessing.py','tests/test_dante_a1_reference_method.py','tests/test_dante_a1_veto_diagnostic.py','tests/test_dante_a1_calibration_method.py','--tb=short')
    if ((Invoke-Linux 'postrun_tests' $testArgs) -ne 0) { throw 'Diagnostic post-run regression failure' }
    Assert-Freeze
    Log 'COMPLETE_VERIFIED_DIAGNOSTIC_ONLY_AWAIT_AUTHOR_C1_STILL_BLOCKED'
    exit 0
} catch {
    Log ('STOP_PRESERVE_EVIDENCE=' + $_.Exception.ToString())
    exit 1
} finally {
    $claim.Dispose()
}
