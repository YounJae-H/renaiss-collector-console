$ErrorActionPreference = 'Stop'

$metadataPath = Join-Path $PSScriptRoot 'renaiss_bot.process.json'
$botLogPath = Join-Path $PSScriptRoot 'bot_stderr.log'
$stdoutLogPath = Join-Path $PSScriptRoot 'renaiss_bot_stdout.log'
$stderrLogPath = Join-Path $PSScriptRoot 'renaiss_bot_process_stderr.log'
$pythonCandidates = @(
    (Join-Path $PSScriptRoot '.venv\Scripts\python.exe'),
    (Get-Command python -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Source)
) | Where-Object { $_ -and (Test-Path -LiteralPath $_) }
$python = $pythonCandidates | Select-Object -First 1

function Get-ManagedProcess {
    if (-not (Test-Path -LiteralPath $metadataPath)) {
        return $null
    }
    try {
        $metadata = Get-Content -LiteralPath $metadataPath -Raw | ConvertFrom-Json
        if ([string]$metadata.workspace -ne [string]$PSScriptRoot) {
            return $null
        }
        $process = Get-Process -Id ([int]$metadata.pid) -ErrorAction Stop
        $expectedStart = [DateTimeOffset]::Parse([string]$metadata.startedAt).UtcDateTime
        $actualStart = $process.StartTime.ToUniversalTime()
        if ([math]::Abs(($actualStart - $expectedStart).TotalSeconds) -gt 3) {
            return $null
        }
        return $process
    } catch {
        return $null
    }
}

$runningProcess = Get-ManagedProcess
if ($runningProcess) {
    Write-Output "Renaiss Telegram bot is already running (PID $($runningProcess.Id))."
    exit 0
}

Remove-Item -LiteralPath $metadataPath -ErrorAction SilentlyContinue

if (-not $python) {
    Write-Error 'Python was not found.'
    exit 1
}

& $python (Join-Path $PSScriptRoot 'live_bot_preflight.py')
if ($LASTEXITCODE -ne 0) {
    Write-Error 'Renaiss live bot preflight failed. No process was started.'
    exit 1
}

$sessionId = [guid]::NewGuid().ToString('N')
$env:RENAISS_RUNTIME_SESSION_ID = $sessionId
try {
    $process = Start-Process `
        -FilePath $python `
        -ArgumentList @('-u', 'bot.py') `
        -WorkingDirectory $PSScriptRoot `
        -RedirectStandardOutput $stdoutLogPath `
        -RedirectStandardError $stderrLogPath `
        -WindowStyle Hidden `
        -PassThru
} finally {
    Remove-Item Env:RENAISS_RUNTIME_SESSION_ID -ErrorAction SilentlyContinue
}

$metadata = [ordered]@{
    pid = $process.Id
    startedAt = $process.StartTime.ToUniversalTime().ToString('o')
    workspace = $PSScriptRoot
    sessionId = $sessionId
}
$metadata | ConvertTo-Json | Set-Content -LiteralPath $metadataPath -Encoding UTF8

$readyMarker = "session_id=$sessionId"
for ($attempt = 1; $attempt -le 30; $attempt++) {
    Start-Sleep -Seconds 1
    if ($process.HasExited) {
        Remove-Item -LiteralPath $metadataPath -ErrorAction SilentlyContinue
        Write-Error 'Renaiss Telegram bot exited during startup. Check ignored local runtime logs.'
        exit 1
    }
    if (Test-Path -LiteralPath $botLogPath) {
        $match = Select-String -LiteralPath $botLogPath -SimpleMatch $readyMarker -ErrorAction SilentlyContinue | Select-Object -Last 1
        if ($match) {
            Write-Output "Renaiss Telegram bot started (PID $($process.Id))."
            exit 0
        }
    }
}

Write-Error 'Renaiss Telegram bot did not report ready within 30 seconds. Check ignored local runtime logs.'
exit 1
