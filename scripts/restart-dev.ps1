param(
  [int]$FrontendPort = 5175,
  [int]$ParserPort = 8000,
  [int]$Module2Port = 8002,
  [int]$Module3Port = 8003,
  [int]$Module4Port = 8004,
  [int]$Module5Port = 8005
)

$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $repoRoot 'devlogs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

function Get-ListeningPids {
  param([int]$Port)

  $pids = @()
  $lines = netstat -ano -p tcp | Select-String -Pattern ":$Port\s" | ForEach-Object { $_.Line.Trim() }
  foreach ($line in $lines) {
    if ($line -match 'LISTENING\s+(\d+)$') {
      $pids += [int]$Matches[1]
    }
  }
  return $pids | Select-Object -Unique
}

function Stop-Port {
  param([int]$Port)

  $pids = Get-ListeningPids -Port $Port
  foreach ($processId in $pids) {
    try {
      Stop-Process -Id $processId -Force -ErrorAction Stop
    }
    catch {
      # best-effort
    }
  }
}

function Wait-Port {
  param(
    [int]$Port,
    [int]$Seconds = 20
  )

  $sw = [Diagnostics.Stopwatch]::StartNew()
  while ($sw.Elapsed.TotalSeconds -lt $Seconds) {
    $pids = Get-ListeningPids -Port $Port
    if ($pids.Count -gt 0) {
      return $pids[0]
    }
    Start-Sleep -Milliseconds 300
  }
  throw "Timed out waiting for port $Port to start listening."
}

Write-Host "Stopping existing dev servers (ports $FrontendPort, $ParserPort, $Module2Port, $Module3Port, $Module4Port, $Module5Port)..."
Stop-Port -Port $FrontendPort
Stop-Port -Port $ParserPort
Stop-Port -Port $Module2Port
Stop-Port -Port $Module3Port
Stop-Port -Port $Module4Port
Stop-Port -Port $Module5Port

Start-Sleep -Seconds 1

$frontendOut = Join-Path $logDir 'frontend.out.log'
$frontendErr = Join-Path $logDir 'frontend.err.log'
$parserOut = Join-Path $logDir 'module1.out.log'
$parserErr = Join-Path $logDir 'module1.err.log'
$m2Out = Join-Path $logDir 'module2.out.log'
$m2Err = Join-Path $logDir 'module2.err.log'
$m3Out = Join-Path $logDir 'module3.out.log'
$m3Err = Join-Path $logDir 'module3.err.log'
$m4Out = Join-Path $logDir 'module4.out.log'
$m4Err = Join-Path $logDir 'module4.err.log'
$m5Out = Join-Path $logDir 'module5.out.log'
$m5Err = Join-Path $logDir 'module5.err.log'

Write-Host 'Starting frontend (Vite)...'
Start-Process -WindowStyle Hidden -FilePath cmd.exe -ArgumentList @('/c', 'npm', 'run', 'dev', '--', '--host', '127.0.0.1', '--port', "$FrontendPort") -WorkingDirectory (Join-Path $repoRoot 'platform/frontend') -RedirectStandardOutput $frontendOut -RedirectStandardError $frontendErr | Out-Null

Write-Host 'Starting module1 resume parser (FastAPI)...'
Start-Process -WindowStyle Hidden -FilePath (Join-Path $repoRoot 'module1/backend/.venv/Scripts/python.exe') -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', "$ParserPort") -WorkingDirectory (Join-Path $repoRoot 'module1/backend') -RedirectStandardOutput $parserOut -RedirectStandardError $parserErr | Out-Null

Write-Host 'Starting module2 written test backend (FastAPI)...'
Start-Process -WindowStyle Hidden -FilePath (Join-Path $repoRoot 'module2/backend/.venv/Scripts/python.exe') -ArgumentList @('-m', 'uvicorn', 'main:app', '--host', '127.0.0.1', '--port', "$Module2Port") -WorkingDirectory (Join-Path $repoRoot 'module2/backend') -RedirectStandardOutput $m2Out -RedirectStandardError $m2Err | Out-Null

Write-Host 'Starting module3 AI interview backend (FastAPI + Ollama)...'
Start-Process -WindowStyle Hidden -FilePath (Join-Path $repoRoot 'module3/backend/.venv/Scripts/python.exe') -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', "$Module3Port") -WorkingDirectory (Join-Path $repoRoot 'module3/backend') -RedirectStandardOutput $m3Out -RedirectStandardError $m3Err | Out-Null

Write-Host 'Starting module4 coding test backend (fallback)...'
Start-Process -WindowStyle Hidden -FilePath py -ArgumentList @('-3', 'fallback_server.py', '--host', '127.0.0.1', '--port', "$Module4Port") -WorkingDirectory (Join-Path $repoRoot 'module4/backend') -RedirectStandardOutput $m4Out -RedirectStandardError $m4Err | Out-Null

Write-Host 'Starting module5 fallback backend...'
Start-Process -WindowStyle Hidden -FilePath py -ArgumentList @('-3', 'fallback_server.py') -WorkingDirectory (Join-Path $repoRoot 'module5/backend') -RedirectStandardOutput $m5Out -RedirectStandardError $m5Err | Out-Null

$frontendPid = Wait-Port -Port $FrontendPort
$parserPid = Wait-Port -Port $ParserPort
$module2Pid = Wait-Port -Port $Module2Port -Seconds 120
$module3Pid = Wait-Port -Port $Module3Port
$module4Pid = Wait-Port -Port $Module4Port
$module5Pid = Wait-Port -Port $Module5Port

Set-Content -LiteralPath (Join-Path $logDir 'frontend.pid') -Value $frontendPid -Encoding ascii
Set-Content -LiteralPath (Join-Path $logDir 'module1.pid') -Value $parserPid -Encoding ascii
Set-Content -LiteralPath (Join-Path $logDir 'module2.pid') -Value $module2Pid -Encoding ascii
Set-Content -LiteralPath (Join-Path $logDir 'module3.pid') -Value $module3Pid -Encoding ascii
Set-Content -LiteralPath (Join-Path $logDir 'module4.pid') -Value $module4Pid -Encoding ascii
Set-Content -LiteralPath (Join-Path $logDir 'module5.pid') -Value $module5Pid -Encoding ascii

Write-Host "Frontend listening on $FrontendPort (PID $frontendPid)"
Write-Host "Module1 listening on $ParserPort (PID $parserPid)"
Write-Host "Module2 listening on $Module2Port (PID $module2Pid)"
Write-Host "Module3 listening on $Module3Port (PID $module3Pid)"
Write-Host "Module4 listening on $Module4Port (PID $module4Pid)"
Write-Host "Module5 listening on $Module5Port (PID $module5Pid)"
