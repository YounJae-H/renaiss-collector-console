$ErrorActionPreference = 'Stop'

$envPath = Join-Path $PSScriptRoot '.env'
$dashboardEnvPath = Join-Path $PSScriptRoot 'dashboard\.env.local'

function Set-DotEnvValue {
    param(
        [string]$Path,
        [string]$Name,
        [string]$Value
    )

    $lines = New-Object 'System.Collections.Generic.List[string]'
    foreach ($line in [System.IO.File]::ReadAllLines($Path)) {
        [void]$lines.Add($line)
    }

    $updated = $false
    for ($index = 0; $index -lt $lines.Count; $index++) {
        if ($lines[$index] -match ('^\s*' + [regex]::Escape($Name) + '\s*=')) {
            $lines[$index] = "$Name=$Value"
            $updated = $true
            break
        }
    }
    if (-not $updated) {
        [void]$lines.Add("$Name=$Value")
    }

    $utf8WithoutBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllLines($Path, $lines, $utf8WithoutBom)
}

if (-not (Test-Path -LiteralPath $envPath)) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot '.env.example') -Destination $envPath
}
if (-not (Test-Path -LiteralPath $dashboardEnvPath)) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'dashboard\.env.example') -Destination $dashboardEnvPath
}

$secureConnectionTemplate = Read-Host 'Paste the Supabase Session pooler URL exactly as shown (input hidden)' -AsSecureString
$urlPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureConnectionTemplate)
try {
    $connectionTemplate = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($urlPointer).Trim()
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($urlPointer)
}

$secureDatabasePassword = Read-Host 'Enter the Supabase database password (input hidden)' -AsSecureString
$passwordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureDatabasePassword)
try {
    $databasePassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPointer)
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer)
}

if ([string]::IsNullOrWhiteSpace($databasePassword)) {
    $connectionTemplate = $null
    Write-Error 'The Supabase database password is empty.'
    exit 1
}

if ($connectionTemplate -notmatch '^(postgres(?:ql)?://[^:/?#]+:)([^@]*)(@[^\s]+)$') {
    $connectionTemplate = $null
    $databasePassword = $null
    Write-Error 'The Session pooler URL format is invalid.'
    exit 1
}
$connectionPrefix = $Matches[1]
$connectionSuffix = $Matches[3]
$encodedPassword = [Uri]::EscapeDataString($databasePassword)
$connectionUrl = $connectionPrefix + $encodedPassword + $connectionSuffix
$connectionTemplate = $null
$databasePassword = $null
$encodedPassword = $null

try {
    $parsedUrl = [Uri]$connectionUrl
} catch {
    Write-Error 'The value is not a valid PostgreSQL URL.'
    exit 1
}

$validScheme = $parsedUrl.Scheme -in @('postgres', 'postgresql')
$validHost = $parsedUrl.Host -like '*.pooler.supabase.com'
$validPort = $parsedUrl.Port -eq 5432
$hasCredentials = -not [string]::IsNullOrWhiteSpace($parsedUrl.UserInfo) -and $parsedUrl.UserInfo.Contains(':')
if (-not $validScheme -or -not $validHost -or -not $validPort -or -not $hasCredentials) {
    $connectionUrl = $null
    Write-Error 'Use the Supabase Session pooler URL from Connect. It must use a pooler.supabase.com host and port 5432.'
    exit 1
}

$pythonCandidates = @(
    (Join-Path $PSScriptRoot '.venv\Scripts\python.exe'),
    (Get-Command python -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Source)
) | Where-Object { $_ -and (Test-Path -LiteralPath $_) }
$python = $pythonCandidates | Select-Object -First 1
if (-not $python) {
    $connectionUrl = $null
    Write-Error 'Python was not found.'
    exit 1
}

$previousDatabaseUrl = $env:RENAISS_DATABASE_URL
$previousAutoInit = $env:DB_AUTO_INIT
try {
    $env:RENAISS_DATABASE_URL = $connectionUrl
    $env:DB_AUTO_INIT = 'true'
    & $python (Join-Path $PSScriptRoot 'live_bot_preflight.py') --database-only
    if ($LASTEXITCODE -ne 0) {
        Write-Error 'Supabase validation failed. No local env file was changed.'
        exit 1
    }
} finally {
    if ($null -eq $previousDatabaseUrl) {
        Remove-Item Env:RENAISS_DATABASE_URL -ErrorAction SilentlyContinue
    } else {
        $env:RENAISS_DATABASE_URL = $previousDatabaseUrl
    }
    if ($null -eq $previousAutoInit) {
        Remove-Item Env:DB_AUTO_INIT -ErrorAction SilentlyContinue
    } else {
        $env:DB_AUTO_INIT = $previousAutoInit
    }
}

Set-DotEnvValue -Path $envPath -Name 'RENAISS_DATABASE_URL' -Value $connectionUrl
Set-DotEnvValue -Path $envPath -Name 'DB_AUTO_INIT' -Value 'true'
Set-DotEnvValue -Path $dashboardEnvPath -Name 'RENAISS_DATABASE_URL' -Value $connectionUrl
$connectionUrl = $null

Write-Output 'Supabase is configured for the Renaiss bot and dashboard.'
