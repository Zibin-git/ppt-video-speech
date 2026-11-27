# Stop only the PPT Video Speech service on the configured port.
$port = 8767
if ($env:PPTVS_PORT) { $port = [int]$env:PPTVS_PORT }
$conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
if (-not $conns) {
  Write-Host "No service is listening on port $port."
  exit 0
}
$ids = $conns | Select-Object -ExpandProperty OwningProcess -Unique
foreach ($procId in $ids) {
  $p = Get-Process -Id $procId -ErrorAction SilentlyContinue
  if ($p) {
    Write-Host "Stopping process $procId ($($p.ProcessName)) on port $port"
    Stop-Process -Id $procId -Force -Confirm:$false
  }
}
