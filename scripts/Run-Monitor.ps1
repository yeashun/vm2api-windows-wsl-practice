. (Join-Path $PSScriptRoot 'Common.ps1')
$path = Join-Path $PrivateRoot 'python-path.txt'
$python = if (Test-Path -LiteralPath $path) { (Get-Content -LiteralPath $path -Raw -Encoding UTF8).Trim() } else { Get-PracticePython }
& $python (Join-Path $PSScriptRoot 'monitor.py') *> (Join-Path $PrivateRoot 'monitor-last.log')
exit $LASTEXITCODE
