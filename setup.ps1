# Set paths for the current PowerShell session only. No network or global installation.
$root = $PSScriptRoot
if ($root -notlike 'D:\*') {throw 'Use D: for the Windows development setup. review.py runs independently.'}
Set-Location -LiteralPath $root
foreach ($name in 'tmp','outputs','cache','cache\pip','cache\python','cache\hf','cache\torch','cache\rf','cache\matplotlib') {
    New-Item -ItemType Directory -Force -Path (Join-Path $root $name) | Out-Null
}
$env:TEMP=$env:TMP=$env:TMPDIR="$root\tmp"
$env:PYTHONPYCACHEPREFIX="$root\cache\python"
$env:PYTHONUTF8='1'
$env:PYTHONNOUSERSITE='1'
$env:PIP_DISABLE_PIP_VERSION_CHECK='1'
$env:PIP_CACHE_DIR="$root\cache\pip"
$env:HF_HOME="$root\cache\hf"
$env:TORCH_HOME="$root\cache\torch"
$env:RF_HOME="$root\cache\rf"
$env:HF_HUB_DISABLE_TELEMETRY='1'
$env:OMP_NUM_THREADS=$env:MKL_NUM_THREADS='3'
$env:MPLCONFIGDIR="$root\cache\matplotlib"
