. (Join-Path $PSScriptRoot 'Common.ps1')
$config = Read-PracticeConfig
Protect-BackupDirectory $config.backup_directory
