$ErrorActionPreference = 'Stop'

$metadataPath = Join-Path $PSScriptRoot 'renaiss_bot.process.json'
if (-not (Test-Path -LiteralPath $metadataPath)) {
    Write-Output 'Renaiss Telegram bot is not running.'
    exit 0
}

try {
    $metadata = Get-Content -LiteralPath $metadataPath -Raw | ConvertFrom-Json
    if ([string]$metadata.workspace -ne [string]$PSScriptRoot) {
        throw 'Runtime metadata belongs to another workspace.'
    }
    $process = Get-Process -Id ([int]$metadata.pid) -ErrorAction Stop
    $expectedStart = [DateTimeOffset]::Parse([string]$metadata.startedAt).UtcDateTime
    $actualStart = $process.StartTime.ToUniversalTime()
    if ([math]::Abs(($actualStart - $expectedStart).TotalSeconds) -gt 3) {
        throw 'PID was reused by another process.'
    }
} catch {
    Write-Error 'Refusing to stop a process because Renaiss runtime identity could not be verified.'
    exit 1
}

Stop-Process -Id $process.Id
$process.WaitForExit(10000)
if (-not $process.HasExited) {
    Stop-Process -Id $process.Id -Force
}
Remove-Item -LiteralPath $metadataPath -ErrorAction SilentlyContinue
Write-Output "Renaiss Telegram bot stopped (PID $($process.Id))."
