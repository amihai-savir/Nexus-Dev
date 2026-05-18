<#
.SYNOPSIS
    NexusOps — Start backend and frontend dev servers.
.DESCRIPTION
    Launches the FastAPI backend (port 8001) and Vite frontend (port 3000) in parallel.
    Press Ctrl+C to stop both.
.PARAMETER BackendPort
    Port for the backend server (default 8001).
.PARAMETER FrontendPort
    Port for the frontend dev server (default 3000).
.PARAMETER SkipInstall
    Skip dependency installation.
#>
param(
    [int]$BackendPort = 8001,
    [int]$FrontendPort = 3000,
    [switch]$SkipInstall
)

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  NexusOps — Development Server Launcher" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# ---------- Install dependencies ----------
if (-not $SkipInstall) {
    Write-Host "[1/4] Installing backend dependencies..." -ForegroundColor Yellow
    Push-Location "$Root\backend"
    pip install -r requirements.txt --quiet 2>&1 | Out-Null
    Pop-Location
    Write-Host "       Done." -ForegroundColor Green

    Write-Host "[2/4] Installing frontend dependencies..." -ForegroundColor Yellow
    Push-Location "$Root\frontend"
    & npm install --silent 2>&1 | Out-Null
    Pop-Location
    Write-Host "       Done." -ForegroundColor Green
} else {
    Write-Host "[1/4] Skipping backend install (--SkipInstall)" -ForegroundColor DarkGray
    Write-Host "[2/4] Skipping frontend install (--SkipInstall)" -ForegroundColor DarkGray
}

# ---------- Kill anything on our ports ----------
Write-Host "[3/4] Checking ports $BackendPort and $FrontendPort..." -ForegroundColor Yellow
foreach ($port in @($BackendPort, $FrontendPort)) {
    $conns = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        try { Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue } catch {}
    }
}
Start-Sleep -Seconds 1
Write-Host "       Ports clear." -ForegroundColor Green

# ---------- Launch servers ----------
Write-Host "[4/4] Starting servers..." -ForegroundColor Yellow
Write-Host ""

$backendJob = Start-Job -Name "NexusOps-Backend" -ScriptBlock {
    param($root, $port)
    Set-Location "$root\backend"
    python -m uvicorn app.main:app --host 0.0.0.0 --port $port --reload 2>&1
} -ArgumentList $Root, $BackendPort

$frontendJob = Start-Job -Name "NexusOps-Frontend" -ScriptBlock {
    param($root, $port)
    Set-Location "$root\frontend"
    & npx vite --port $port --host 0.0.0.0 2>&1
} -ArgumentList $Root, $FrontendPort

Start-Sleep -Seconds 4

Write-Host "  Backend  -> http://localhost:$BackendPort" -ForegroundColor Green
Write-Host "  Frontend -> http://localhost:$FrontendPort" -ForegroundColor Green
Write-Host "  API Docs -> http://localhost:$BackendPort/docs" -ForegroundColor Green
Write-Host ""
Write-Host "  Press Ctrl+C to stop both servers." -ForegroundColor DarkGray
Write-Host ""

# ---------- Tail logs ----------
try {
    while ($true) {
        # Print backend output
        $out = Receive-Job -Job $backendJob -ErrorAction SilentlyContinue
        if ($out) { $out | ForEach-Object { Write-Host "[BACKEND]  $_" -ForegroundColor Blue } }

        # Print frontend output
        $out = Receive-Job -Job $frontendJob -ErrorAction SilentlyContinue
        if ($out) { $out | ForEach-Object { Write-Host "[FRONTEND] $_" -ForegroundColor Magenta } }

        # Check if either died
        if ($backendJob.State -eq "Failed") {
            Write-Host "Backend crashed!" -ForegroundColor Red
            Receive-Job -Job $backendJob | Write-Host -ForegroundColor Red
            break
        }
        if ($frontendJob.State -eq "Failed") {
            Write-Host "Frontend crashed!" -ForegroundColor Red
            Receive-Job -Job $frontendJob | Write-Host -ForegroundColor Red
            break
        }

        Start-Sleep -Milliseconds 500
    }
} finally {
    Write-Host "`nShutting down..." -ForegroundColor Yellow
    Stop-Job -Job $backendJob -ErrorAction SilentlyContinue
    Stop-Job -Job $frontendJob -ErrorAction SilentlyContinue
    Remove-Job -Job $backendJob -Force -ErrorAction SilentlyContinue
    Remove-Job -Job $frontendJob -Force -ErrorAction SilentlyContinue
    Write-Host "All servers stopped." -ForegroundColor Green
}
