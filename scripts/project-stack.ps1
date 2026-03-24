param(
  [ValidateSet("all", "start", "logs", "health", "status", "stop")]
  [string]$Action = "all",

  [string]$Context = "default",

  [int]$LogTail = 80,

  [switch]$NoBuild,

  [int]$DockerWaitSeconds = 180
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent $ScriptDir
$DockerDesktopExe = "C:\Program Files\Docker\Docker\Docker Desktop.exe"

function Write-Step {
  param([string]$Message)
  Write-Host ""
  Write-Host "[$(Get-Date -Format 'HH:mm:ss')] $Message" -ForegroundColor Cyan
}

function Test-DockerReady {
  try {
    & docker --context $Context info *> $null
    return ($LASTEXITCODE -eq 0)
  }
  catch {
    return $false
  }
}

function Ensure-DockerReady {
  if (Test-DockerReady) {
    Write-Step "Docker engine is ready (context: $Context)."
    return
  }

  if (-not (Test-Path $DockerDesktopExe)) {
    throw "Docker is not ready and Docker Desktop was not found: $DockerDesktopExe"
  }

  Write-Step "Docker is not ready. Starting Docker Desktop..."
  Start-Process $DockerDesktopExe

  $deadline = (Get-Date).AddSeconds($DockerWaitSeconds)
  while ((Get-Date) -lt $deadline) {
    Start-Sleep -Seconds 5
    if (Test-DockerReady) {
      Write-Step "Docker is ready."
      return
    }
  }

  throw "Docker did not become ready within $DockerWaitSeconds seconds."
}

function Compose-Up {
  Write-Step "Starting project containers..."
  if ($NoBuild) {
    & docker --context $Context compose up -d
  }
  else {
    & docker --context $Context compose up -d --build
  }
}

function Compose-Down {
  Write-Step "Stopping project containers..."
  & docker --context $Context compose down
}

function Show-Status {
  Write-Step "Container status:"
  & docker --context $Context compose ps
}

function Show-Logs {
  Write-Step "Backend logs (last $LogTail lines):"
  & docker --context $Context compose logs --tail=$LogTail backend
  Write-Step "Nginx logs (last $LogTail lines):"
  & docker --context $Context compose logs --tail=$LogTail nginx
}

function Test-HttpUrl {
  param([string]$Url)

  try {
    $resp = Invoke-WebRequest -Uri $Url -Method Get -TimeoutSec 10 -UseBasicParsing
    return @{
      ok = $true
      code = [int]$resp.StatusCode
      detail = "OK"
    }
  }
  catch {
    $code = 0
    $detail = $_.Exception.Message
    if ($_.Exception.Response) {
      try {
        $code = [int]$_.Exception.Response.StatusCode.value__
      }
      catch {
        $code = 0
      }
    }

    # Accept 4xx as reachable; fail on network errors / 5xx.
    $ok = ($code -ge 400 -and $code -lt 500)
    if ($code -ge 500) {
      $ok = $false
    }

    return @{
      ok = $ok
      code = $code
      detail = $detail
    }
  }
}

function Run-HealthChecks {
  Write-Step "Running health checks..."

  $allOk = $true

  $psJson = & docker --context $Context compose ps --format json
  $services = @()
  if ($psJson) {
    $services = @($psJson | ConvertFrom-Json)
  }

  if ($services.Count -eq 0) {
    Write-Host " - No compose services found." -ForegroundColor Red
    $allOk = $false
  }
  else {
    foreach ($svc in $services) {
      $name = $svc.Service
      $state = $svc.State
      if ($state -eq "running") {
        Write-Host " - Service ${name}: running" -ForegroundColor Green
      }
      else {
        Write-Host " - Service ${name}: $state" -ForegroundColor Red
        $allOk = $false
      }
    }
  }

  $checks = @(
    @{ name = "Frontend"; url = "http://127.0.0.1/" },
    @{ name = "Nginx API Proxy"; url = "http://127.0.0.1/stage-api/" },
    @{ name = "Backend Direct"; url = "http://127.0.0.1:8000/api/" }
  )

  foreach ($c in $checks) {
    $result = Test-HttpUrl -Url $c.url
    if ($result.ok) {
      $codeText = if ($result.code -gt 0) { "HTTP $($result.code)" } else { "reachable" }
      Write-Host " - $($c.name): $codeText" -ForegroundColor Green
    }
    else {
      $codeText = if ($result.code -gt 0) { "HTTP $($result.code)" } else { "no response" }
      Write-Host " - $($c.name): FAILED ($codeText)" -ForegroundColor Red
      $allOk = $false
    }
  }

  if ($allOk) {
    Write-Step "Health checks passed."
  }
  else {
    throw "Health checks failed. See output above."
  }
}

Set-Location $RepoRoot
Write-Step "Repo root: $RepoRoot"

switch ($Action) {
  "all" {
    Ensure-DockerReady
    Compose-Up
    Show-Status
    Show-Logs
    Run-HealthChecks
  }
  "start" {
    Ensure-DockerReady
    Compose-Up
    Show-Status
  }
  "logs" {
    Ensure-DockerReady
    Show-Logs
  }
  "health" {
    Ensure-DockerReady
    Run-HealthChecks
  }
  "status" {
    Ensure-DockerReady
    Show-Status
  }
  "stop" {
    Ensure-DockerReady
    Compose-Down
  }
  default {
    throw "Unsupported action: $Action"
  }
}

Write-Step "Done."
Write-Host "Useful URLs:" -ForegroundColor Yellow
Write-Host " - Frontend: http://localhost"
Write-Host " - Backend API (direct): http://localhost:8000/api/"
