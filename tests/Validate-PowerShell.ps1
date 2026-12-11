$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$failures = @()
foreach ($file in @(Get-ChildItem -LiteralPath (Join-Path $root 'scripts') -Filter '*.ps1')) {
    $tokens = $null
    $errors = $null
    [System.Management.Automation.Language.Parser]::ParseFile($file.FullName, [ref]$tokens, [ref]$errors) | Out-Null
    foreach ($error in $errors) { $failures += $file.Name + ': ' + $error.Message }
}
if ($failures.Count) { throw ($failures -join "`n") }
Write-Output 'PowerShell syntax passed; no installation commands were executed.'
