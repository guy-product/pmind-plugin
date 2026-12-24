# run-job.ps1: Windows twin of run-job.sh. Runs one brain job unattended with `claude -p`,
# logs cost and duration, exits non-zero on failure. Same prompt files, front matter and log.
#
#   pwsh -NoProfile -File core\scripts\jobs\run-job.ps1 weekly-digest
#   pwsh -NoProfile -File core\scripts\jobs\run-job.ps1 weekly-digest -DryRun
#   pwsh -NoProfile -File core\scripts\jobs\run-job.ps1 weekly-digest -Tools 'Read,Grep' -Budget 1
#
# Exit: 0 done, 1 the run failed or reported an error, 2 bad arguments, 3 another run of the job holds the lock.

param(
  [Parameter(Mandatory = $true, Position = 0)][string]$Job,
  [switch]$DryRun,
  [string]$Tools,
  [string]$Deny,
  [string]$Mode,
  [string]$Budget,
  [string]$Model
)

$ErrorActionPreference = 'Stop'
$Here = $PSScriptRoot
$Brain = (Resolve-Path (Join-Path $Here '..\..\..')).Path
$Logs = Join-Path $Here 'logs'

if ($Job -notmatch '^[A-Za-z0-9._-]+$') { Write-Error 'job name may hold only letters, digits, dot, dash, underscore' -ErrorAction Continue; exit 2 }
$PromptFile = Join-Path $Here "prompts\$Job.md"
if (-not (Test-Path $PromptFile)) { Write-Error "no prompt file: $PromptFile" -ErrorAction Continue; exit 2 }

# Front matter: lines between a first-line '---' and the next '---'.
$Lines = @(Get-Content -Encoding utf8 $PromptFile)
$Fm = @{}
$BodyStart = 0
if ($Lines.Count -gt 0 -and $Lines[0].Trim() -eq '---') {
  for ($i = 1; $i -lt $Lines.Count; $i++) {
    if ($Lines[$i].Trim() -eq '---') { $BodyStart = $i + 1; break }
    $c = $Lines[$i].IndexOf(':')
    if ($c -gt 0) { $Fm[$Lines[$i].Substring(0, $c).Trim()] = $Lines[$i].Substring($c + 1).Trim() }
  }
}
function Pick([string]$cli, [string]$key, [string]$default) {
  if ($cli) { return $cli }
  if ($Fm.ContainsKey($key) -and $Fm[$key]) { return $Fm[$key] }
  return $default
}

# Defaults: read and write files in the brain, nothing else. No shell, no web, no connectors.
$ToolsV  = Pick $Tools  'allowed-tools'    'Read,Glob,Grep,Write,Edit'
$DenyV   = Pick $Deny   'disallowed-tools' 'Bash,WebFetch,WebSearch'
$ModeV   = Pick $Mode   'permission-mode'  'dontAsk'
$BudgetV = Pick $Budget 'max-budget-usd'   ''
$ModelV  = Pick $Model  'model'            ''

$Today = (Get-Date).ToString('yyyy-MM-dd')
$Stamp = (Get-Date).ToString('yyyyMMdd-HHmmss')
$Prompt = ($Lines[$BodyStart..($Lines.Count - 1)] -join "`n")
$Prompt = $Prompt.Replace('@BRAIN@', ($Brain -replace '\\', '/')).Replace('@TODAY@', $Today).Replace('@JOB@', $Job)

$ClaudeArgs = @('-p', '--output-format', 'json', '--permission-mode', $ModeV, '--allowedTools', $ToolsV, '--disallowedTools', $DenyV)
if ($BudgetV) { $ClaudeArgs += @('--max-budget-usd', $BudgetV) }
if ($ModelV) { $ClaudeArgs += @('--model', $ModelV) }

if ($DryRun) {
  Write-Output "job: $Job"
  Write-Output "prompt: $PromptFile ($($Prompt.Length) chars after front matter, sent on stdin)"
  Write-Output "cwd: $Brain"
  Write-Output ("would run: claude " + (($ClaudeArgs | ForEach-Object { if ($_ -match '[\s,*()]') { "'$_'" } else { $_ } }) -join ' ') + ' < <prompt>')
  Write-Output "would log: $Logs\$Job-$Stamp.json and one line in $Logs\jobs.jsonl"
  Write-Output 'prompt head:'
  ($Prompt -split "`n" | Select-Object -First 3) | ForEach-Object { Write-Output "  | $_" }
  exit 0
}

$Claude = (Get-Command claude -ErrorAction SilentlyContinue).Source
if (-not $Claude) { Write-Error 'claude CLI not on PATH' -ErrorAction Continue; exit 1 }
New-Item -ItemType Directory -Force -Path $Logs | Out-Null

# One run per job at a time. A directory create is atomic.
$Lock = Join-Path $Logs "$Job.lock"
try { New-Item -ItemType Directory -Path $Lock -ErrorAction Stop | Out-Null }
catch { Write-Error "$Job already running (lock $Lock); remove it if no run is live" -ErrorAction Continue; exit 3 }

$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$Out = Join-Path $Logs "$Job-$Stamp.json"
$Err = Join-Path $Logs "$Job-$Stamp.err"
$StartIso = (Get-Date).ToString('yyyy-MM-ddTHH:mm:sszzz')
$Sw = [System.Diagnostics.Stopwatch]::StartNew()
try {
  Push-Location $Brain
  try {
    $Prompt | & $Claude @ClaudeArgs 2> $Err | Out-File -FilePath $Out -Encoding utf8
    $Rc = $LASTEXITCODE
  } finally { Pop-Location }
} finally {
  Remove-Item -Recurse -Force $Lock -ErrorAction SilentlyContinue
}
$Wall = [int]$Sw.Elapsed.TotalSeconds

$R = $null
try { $R = Get-Content -Raw -Encoding utf8 $Out | ConvertFrom-Json } catch { }
$Status = 'ok'
if ($Rc -ne 0) { $Status = 'failed' }
elseif (-not $R -or $null -eq $R.total_cost_usd) { $Status = 'no_result' }
elseif ($R.is_error) { $Status = 'error' }

$Entry = [ordered]@{
  job = $Job; start = $StartIso; wall_s = $Wall; exit = $Rc; status = $Status
  subtype = $R.subtype; is_error = $R.is_error; cost_usd = $R.total_cost_usd
  duration_ms = $R.duration_ms; turns = $R.num_turns; session_id = $R.session_id
  output = "logs/$(Split-Path -Leaf $Out)"
}
Add-Content -Path (Join-Path $Logs 'jobs.jsonl') -Value ($Entry | ConvertTo-Json -Compress) -Encoding utf8
if ((Test-Path $Err) -and (Get-Item $Err).Length -eq 0) { Remove-Item $Err }

Write-Output "${Job}: $Status, cost `$$($R.total_cost_usd), ${Wall}s, log $Out"
if ($Status -ne 'ok') { exit 1 }
exit 0
