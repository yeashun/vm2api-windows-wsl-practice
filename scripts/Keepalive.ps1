. (Join-Path $PSScriptRoot 'Common.ps1')
$config = Read-PracticeConfig
& (Get-WslBinary) -d $config.distribution -u root --exec sleep infinity
exit $LASTEXITCODE
