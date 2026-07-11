$ErrorActionPreference = 'Stop'

$metadataPath = Join-Path $PSScriptRoot 'renaiss_bot.process.json'
if (-not (Test-Path -LiteralPath $metadataPath)) {
    Write-Output 'status=stopped'
    exit 1
}

try {
    $metadata = Get-Content -LiteralPath $metadataPath -Raw | ConvertFrom-Json
    if ([string]$metadata.workspace -ne [string]$PSScriptRoot) {
        throw 'Workspace mismatch.'
    }
    $process = Get-Process -Id ([int]$metadata.pid) -ErrorAction Stop
    $expectedStart = [DateTimeOffset]::Parse([string]$metadata.startedAt).UtcDateTime
    $actualStart = $process.StartTime.ToUniversalTime()
    if ([math]::Abs(($actualStart - $expectedStart).TotalSeconds) -gt 3) {
        throw 'Process identity mismatch.'
    }
    Write-Output "status=running pid=$($process.Id)"
    exit 0
} catch {
    Write-Output 'status=stale-metadata'
    exit 1
}
