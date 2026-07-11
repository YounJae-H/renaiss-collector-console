$ErrorActionPreference = 'Stop'

$dashboardDir = Join-Path $PSScriptRoot 'dashboard'
$dashboardPort = 3001
$dashboardUrl = "http://127.0.0.1:$dashboardPort/"
$readyMarker = 'Renaiss Collector Console'
$pidFile = Join-Path $dashboardDir 'dashboard_3001.pid'
$stdoutLog = Join-Path $dashboardDir 'dashboard_3001_stdout.log'
$stderrLog = Join-Path $dashboardDir 'dashboard_3001_stderr.log'
$nodeCandidates = @(
    'C:\Users\lama0\node-portable\node-v22.22.2-win-x64\node.exe',
    (Get-Command node -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Source)
) | Where-Object { $_ -and (Test-Path $_) }

function Test-DashboardReady {
    try {
        $response = Invoke-WebRequest -Uri $dashboardUrl -UseBasicParsing -TimeoutSec 5
        return (
            $response.StatusCode -ge 200 -and
            $response.StatusCode -lt 500 -and
            $response.Content -match [regex]::Escape($readyMarker)
        )
    } catch {
        return $false
    }
}

function Get-DashboardPortPid {
    try {
        $connection = Get-NetTCPConnection -LocalAddress '127.0.0.1' -LocalPort $dashboardPort -State Listen -ErrorAction SilentlyContinue |
            Select-Object -First 1
        if ($connection -and $connection.OwningProcess) {
            return [int]$connection.OwningProcess
        }
    } catch {}
    return $null
}

if (Test-DashboardReady) {
    $portPid = Get-DashboardPortPid
    if ($portPid) {
        Set-Content -Path $pidFile -Value $portPid -Encoding ASCII
    }
    Write-Output "Renaiss dashboard is already responding at $dashboardUrl."
    exit 0
}

$node = $nodeCandidates | Select-Object -First 1
if (-not $node) {
    Write-Error 'No usable Node.js executable found.'
    exit 1
}

if (-not (Test-Path (Join-Path $dashboardDir 'node_modules\next\dist\bin\next'))) {
    Write-Error 'Dashboard dependencies are missing. Run npm install in dashboard first.'
    exit 1
}

if (-not (Test-Path (Join-Path $dashboardDir '.next\BUILD_ID'))) {
    Write-Error 'Dashboard build output is missing. Run npm run build in dashboard first.'
    exit 1
}

Remove-Item -LiteralPath $pidFile -ErrorAction SilentlyContinue

$pathValue = $env:Path
Remove-Item Env:PATH -ErrorAction SilentlyContinue
$env:Path = $pathValue

$process = Start-Process `
    -FilePath $node `
    -ArgumentList @('node_modules\next\dist\bin\next', 'start', '-H', '127.0.0.1', '-p', "$dashboardPort") `
    -WorkingDirectory $dashboardDir `
    -RedirectStandardOutput $stdoutLog `
    -RedirectStandardError $stderrLog `
    -WindowStyle Hidden `
    -PassThru

for ($attempt = 1; $attempt -le 15; $attempt++) {
    Start-Sleep -Seconds 1
    if (Test-DashboardReady) {
        $portPid = Get-DashboardPortPid
        if (-not $portPid) {
            $portPid = $process.Id
        }
        Set-Content -Path $pidFile -Value $portPid -Encoding ASCII
        Write-Output "Renaiss dashboard started at $dashboardUrl (PID $portPid)."
        exit 0
    }
}

Write-Error "Renaiss dashboard did not become ready at $dashboardUrl with marker '$readyMarker'. Check $stderrLog."
exit 1
