. (Join-Path $PSScriptRoot 'Common.ps1')
$config = Read-PracticeConfig
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Run as administrator.' }
$network = Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -and $_.IPv4Address } | Sort-Object InterfaceIndex | Select-Object -First 1
if (-not $network) { throw 'No active IPv4 network.' }
$profile = Get-NetConnectionProfile -InterfaceIndex $network.InterfaceIndex
if ($profile.NetworkCategory -notin @('Private','DomainAuthenticated')) { throw 'LAN access requires a Private or Domain network.' }
$entry = $network.IPv4Address | Select-Object -First 1
$address = [string]$entry.IPAddress
$prefix = [int]$entry.PrefixLength
$octets = [Net.IPAddress]::Parse($address).GetAddressBytes()
for ($i=0; $i -lt 4; $i++) {
    $bits = [Math]::Min(8, [Math]::Max(0, $prefix-8*$i))
    $mask = if ($bits -eq 0) { 0 } else { 256-[Math]::Pow(2,8-$bits) }
    $octets[$i] = $octets[$i] -band [int]$mask
}
$subnet = ($octets -join '.') + '/' + $prefix
$rule = $config.project_name + '-lan'
$path = Join-Path $PrivateRoot 'lan.json'
$previous = if (Test-Path -LiteralPath $path) { Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json } else { $null }
& netsh interface portproxy add v4tov4 "listenaddress=$address" "listenport=$($config.port)" connectaddress=127.0.0.1 "connectport=$($config.port)" protocol=tcp | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Port forwarding failed.' }
if (Get-NetFirewallRule -Name $rule -ErrorAction SilentlyContinue) {
    Set-NetFirewallRule -Name $rule -Enabled True -Direction Inbound -Action Allow -Profile Private,Domain -Protocol TCP -LocalPort $config.port -LocalAddress $address -RemoteAddress $subnet -InterfaceAlias $network.InterfaceAlias -EdgeTraversalPolicy Block | Out-Null
} else {
    New-NetFirewallRule -Name $rule -DisplayName $rule -Direction Inbound -Action Allow -Profile Private,Domain -Protocol TCP -LocalPort $config.port -LocalAddress $address -RemoteAddress $subnet -InterfaceAlias $network.InterfaceAlias -EdgeTraversalPolicy Block | Out-Null
}
if ($previous -and $previous.Address -ne $address) {
    & netsh interface portproxy delete v4tov4 "listenaddress=$($previous.Address)" "listenport=$($previous.Port)" protocol=tcp | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Could not remove the previous practice forwarding rule.' }
}
$state = @{ Address=$address; Port=$config.port; Subnet=$subnet; ApiBase="http://${address}:$($config.port)/v1" }
Write-Utf8 $path ($state | ConvertTo-Json)
Write-Output "LAN console: http://${address}:$($config.port)/console/#/overview"
Write-Output 'Run configure_access.py again to update the local client files; redistribute changed addresses yourself.'
