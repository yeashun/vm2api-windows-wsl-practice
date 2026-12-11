. (Join-Path $PSScriptRoot 'Common.ps1')
$config = Read-PracticeConfig
$keeper = Get-ScheduledTask -TaskName ($config.project_name+'-keepalive') -ErrorAction SilentlyContinue
if ($keeper -and $keeper.State -ne 'Running') { Start-ScheduledTask -TaskName $keeper.TaskName }
if (-not $keeper) { Write-Warning 'Register the keepalive task, or keep Ubuntu open while using the gateway.' }
$linuxRoot = Get-LinuxPath $PracticeRoot $config.distribution
& (Get-WslBinary) -d $config.distribution -u root --exec bash "$linuxRoot/scripts/start-linux.sh" $config.runtime_root
if ($LASTEXITCODE -ne 0) { throw 'Gateway did not become healthy.' }
Write-Output "Console: http://127.0.0.1:$($config.port)/console/#/overview"
