. (Join-Path $PSScriptRoot 'Common.ps1')
$config = Read-PracticeConfig
$linuxRoot = Get-LinuxPath $PracticeRoot $config.distribution
& (Get-WslBinary) -d $config.distribution -u root --exec bash "$linuxRoot/scripts/prepare-linux.sh" $linuxRoot
if ($LASTEXITCODE -ne 0) { throw 'Preparation failed. Read the error above; existing services have not been reset.' }
& (Join-Path $PSScriptRoot 'Start.ps1')
