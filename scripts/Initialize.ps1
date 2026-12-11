param([string]$ConfigPath)
. (Join-Path $PSScriptRoot 'Common.ps1')
$savedConfig = Join-Path $PrivateRoot 'config.json'
if (Test-Path -LiteralPath $savedConfig) { throw 'Already initialized. Edit .private/config.json; credentials have not been overwritten.' }
Protect-PrivateDirectory $PrivateRoot
if (-not $ConfigPath) { $ConfigPath = Join-Path $PracticeRoot 'config/practice.example.json' }
$config = Get-Content -LiteralPath $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
if ($config.runtime_root -notmatch '^/opt/[a-zA-Z0-9_-]+$') { throw 'runtime_root must be a named directory under /opt.' }
if ($config.project_name -notmatch '^[a-z][a-z0-9-]+$') { throw 'Invalid project_name.' }
foreach ($port in @($config.port, $config.postgres_port, $config.redis_port, $config.proxy_port)) {
    if ([int]$port -lt 1024 -or [int]$port -gt 65535) { throw 'Ports must be between 1024 and 65535.' }
}
if (@(@($config.port, $config.postgres_port, $config.redis_port) | Select-Object -Unique).Count -ne 3) { throw 'Application and database ports must differ.' }
function New-RandomSecret {
    $bytes = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    -join ($bytes | ForEach-Object { $_.ToString('x2') })
}
Write-Utf8 $savedConfig ($config | ConvertTo-Json -Depth 6)
$lines = @(
    "COMPOSE_PROJECT_NAME=$($config.project_name)",
    "VM2API_CONTAINER_NAME=$($config.project_name)",
    "VM2API_PG_CONTAINER_NAME=$($config.project_name)-postgres",
    "VM2API_REDIS_CONTAINER_NAME=$($config.project_name)-redis",
    'VM2API_IMAGE=ghcr.io/dofastted/vm2api', 'VM2API_IMAGE_TAG=v1.4.225',
    'VM2API_PG_IMAGE=postgres:18-alpine', 'VM2API_REDIS_IMAGE=redis:8-alpine',
    "VM2API_HOST_ROOT=$($config.runtime_root)", 'VM2API_DB_DRIVER=postgres',
    'VM2API_ADMIN_USER=admin', "VM2API_ADMIN_PASSWORD=$(New-RandomSecret)",
    "VM2API_API_KEY=$(New-RandomSecret)", "VM2API_DB_SECRET=$(New-RandomSecret)",
    'POSTGRES_USER=vm2api', 'POSTGRES_DB=vm2api', "POSTGRES_PASSWORD=$(New-RandomSecret)",
    "REDIS_PASSWORD=$(New-RandomSecret)", "PORT=$($config.port)",
    "VM2API_PG_PORT=$($config.postgres_port)", "VM2API_REDIS_PORT=$($config.redis_port)",
    'HOST=127.0.0.1', "PUBLIC_BASE_URL=http://127.0.0.1:$($config.port)",
    'TZ=Asia/Shanghai', 'NO_PROXY=127.0.0.1,localhost'
)
Write-Utf8 (Join-Path $PrivateRoot 'runtime.env') (($lines -join "`n") + "`n")
Write-Output 'Initialized. Secrets are in .private/runtime.env; do not commit or distribute this file.'
