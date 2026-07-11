$ErrorActionPreference = 'Stop'

$dashboardDir = Join-Path $PSScriptRoot 'dashboard'
$dashboardPort = 3001
$pidFile = Join-Path $dashboardDir 'dashboard_3001.pid'

function Stop-PidIfRunning {
    param(
        [int]$ProcessId,
        [string]$Reason
    )

    try {
        $process = Get-Process -Id $ProcessId -ErrorAction Stop
        Stop-Process -Id $process.Id -Force
        Start-Sleep -Milliseconds 500
        Write-Output "Dashboard stopped ($Reason PID $ProcessId)."
        return $true
    } catch {
        return $false
    }
}

function Stop-DashboardPortProcess {
    $stopped = $false
    try {
        $connections = Get-NetTCPConnection -LocalAddress '127.0.0.1' -LocalPort $dashboardPort -State Listen -ErrorAction SilentlyContinue
        $processIds = $connections | Select-Object -ExpandProperty OwningProcess -Unique
        foreach ($processId in $processIds) {
            if ($processId -and (Stop-PidIfRunning -ProcessId ([int]$processId) -Reason "port $dashboardPort")) {
                $stopped = $true
            }
        }
    } catch {}
    return $stopped
}

$stopped = $false

if (Test-Path $pidFile) {
    $pidText = Get-Content $pidFile -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($pidText -and $pidText -match '^\d+$') {
        $stopped = Stop-PidIfRunning -ProcessId ([int]$pidText) -Reason 'pid file'
    }
}

$portStopped = Stop-DashboardPortProcess

if (-not ($stopped -or $portStopped)) {
    Write-Output 'Dashboard is not running.'
}

Remove-Item -LiteralPath $pidFile -ErrorAction SilentlyContinue
