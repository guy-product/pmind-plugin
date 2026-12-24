# Start a PM Brain: runs core/scripts/start.py with the first Python 3 it finds.
#   powershell -ExecutionPolicy Bypass -File core/scripts/start.ps1 [--dry-run] [--answers FILE] [--root DIR] [--overwrite] [--no-intro]
#   pwsh -File core/scripts/start.ps1 [...]      the same with PowerShell 7, on Windows or Mac
# Stock Windows ships Windows PowerShell 5 (powershell); pwsh is PowerShell 7, a separate install.

$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot 'start.py'
$env:PYTHONIOENCODING = 'utf-8'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

function Test-Python3([string]$exe, [string[]]$pre) {
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { return $false }
    try {
        & $exe @pre -c "import sys; sys.exit(sys.version_info[0] != 3)" 2>$null | Out-Null
        return ($LASTEXITCODE -eq 0)
    } catch { return $false }
}

# The Windows launcher first: python3 there is often a stub that opens the store.
foreach ($c in @(@{exe = 'py'; pre = @('-3')}, @{exe = 'python3'; pre = @()}, @{exe = 'python'; pre = @()})) {
    if (Test-Python3 $c.exe $c.pre) {
        & $c.exe @($c.pre) $script @args
        exit $LASTEXITCODE
    }
}
Write-Error 'start: no Python 3 found. Install it from python.org, then run this again.'
exit 1
