. (Join-Path $PSScriptRoot 'Common.ps1')
$config = Read-PracticeConfig
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Run as administrator to register tasks.' }
$python = Get-PracticePython
$owner = New-ScheduledTaskPrincipal -UserId $identity.Name -LogonType Interactive -RunLevel Highest
$regular = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
$forever = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
foreach ($kind in @('keepalive','start','monitor')) {
    $trigger = if ($kind -eq 'monitor') { New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(2) -RepetitionInterval (New-TimeSpan -Minutes 2) } else { New-ScheduledTaskTrigger -AtLogOn -User $identity.Name }
    if ($kind -eq 'start') { $trigger.Delay = 'PT45S' }
    $file = @{ keepalive='Keepalive.ps1'; start='Start.ps1'; monitor='Run-Monitor.ps1' }[$kind]
    $arguments = '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + (Join-Path $PSScriptRoot $file) + '"'
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $arguments -WorkingDirectory $PracticeRoot
    $settings = if ($kind -eq 'keepalive') { $forever } else { $regular }
    Register-ScheduledTask -TaskName ($config.project_name+'-'+$kind) -Principal $owner -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
}
Write-Utf8 (Join-Path $PrivateRoot 'python-path.txt') $python
Protect-BackupDirectory $config.backup_directory
Start-ScheduledTask -TaskName ($config.project_name+'-keepalive')
Write-Output 'Registered login startup, unlimited keepalive, and two-minute monitor tasks.'
