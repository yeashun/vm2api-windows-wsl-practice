$ErrorActionPreference = 'Stop'
$PracticeRoot = Split-Path -Parent $PSScriptRoot
$PrivateRoot = Join-Path $PracticeRoot '.private'
function Read-PracticeConfig {
    $path = Join-Path $PrivateRoot 'config.json'
    if (-not (Test-Path -LiteralPath $path)) { throw 'Run scripts/Initialize.ps1 first.' }
    Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json
}
function Get-WslBinary {
    (Get-Command wsl.exe -ErrorAction Stop).Source
}
function Get-LinuxPath([string]$Path, [string]$Distribution) {
    $result = & (Get-WslBinary) -d $Distribution -u root --exec wslpath -a -u $Path
    if ($LASTEXITCODE -ne 0) { throw 'Could not translate the Windows path in WSL.' }
    ($result -join '').Trim()
}
function Protect-PrivateDirectory([string]$Path) {
    New-Item -ItemType Directory -Path $Path -Force | Out-Null
    $owner = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
    & icacls.exe $Path /inheritance:r /grant:r ('*'+$owner.Value+':(OI)(CI)F') '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' /Q | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Could not protect the private directory. Use a directory owned by your Windows account.' }
    $allowed = @($owner.Value, 'S-1-5-18', 'S-1-5-32-544')
    $acl = Get-Acl -LiteralPath $Path
    if (-not $acl.AreAccessRulesProtected) { throw 'Private directory still inherits permissions.' }
    foreach ($entry in $acl.Access) {
        $sid = $entry.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
        if ($sid -notin $allowed) { throw 'Private directory has an unexpected explicit permission; review its permissions before continuing.' }
    }
}
function Write-Utf8([string]$Path, [string]$Value) {
    [System.IO.File]::WriteAllText($Path, $Value, (New-Object System.Text.UTF8Encoding($false)))
}
function Get-PracticePython {
    (Get-Command python.exe -ErrorAction Stop).Source
}
function Protect-BackupDirectory([string]$Path) {
    $absolute = [IO.Path]::GetFullPath($Path)
    if (-not [IO.Path]::IsPathRooted($Path) -or $absolute.TrimEnd('\') -eq [IO.Path]::GetPathRoot($absolute).TrimEnd('\')) { throw 'Use a named absolute backup directory.' }
    $marker = Join-Path $absolute '.practice-backup-owned'
    if ((Test-Path -LiteralPath $absolute) -and -not (Test-Path -LiteralPath $marker)) {
        if (@(Get-ChildItem -LiteralPath $absolute -Force).Count -gt 0) { throw 'Refusing to change permissions on an unrelated nonempty backup directory.' }
    }
    Protect-PrivateDirectory $absolute
    Write-Utf8 $marker "vm2api practice backup directory`n"
}
