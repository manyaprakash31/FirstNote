$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

if (-not (Test-Path "$Root\.env")) {
    Copy-Item "$Root\.env.example" "$Root\.env"
}

if (-not (Test-Path "$Root\.venv\Scripts\python.exe")) {
    Write-Host "Creating Python virtual environment (.venv)..."
    python -m venv "$Root\.venv"
    & "$Root\.venv\Scripts\python.exe" -m pip install --upgrade pip
    & "$Root\.venv\Scripts\pip.exe" install -r "$Root\backend\requirements.txt"
}

if (-not (Test-Path "$Root\frontend\node_modules")) {
    Write-Host "Installing frontend dependencies..."
    Push-Location "$Root\frontend"
    npm ci
    Pop-Location
}

Write-Host "Running database migrations and idempotent seed..."
Push-Location "$Root\backend"
& "$Root\.venv\Scripts\alembic.exe" upgrade head
& "$Root\.venv\Scripts\python.exe" -m app.seed
Pop-Location

$mailpitExe = "$Root\.tools\mailpit\mailpit.exe"
$procs = @()

try {
    if (Test-Path $mailpitExe) {
        Write-Host "Starting Mailpit on SMTP 127.0.0.1:1025 and Web UI http://localhost:8025 ..."
        $procs += Start-Process -FilePath $mailpitExe -ArgumentList "--smtp 127.0.0.1:1025 --listen 0.0.0.0:8025" -PassThru -NoNewWindow
    } else {
        Write-Warning "Mailpit binary not found at $mailpitExe. Test sends will fail unless Mailpit or another SMTP catcher runs on port 1025."
    }

    Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..."
    $procs += Start-Process -FilePath "$Root\.venv\Scripts\uvicorn.exe" -ArgumentList "app.main:app --host 127.0.0.1 --port 8000" -WorkingDirectory "$Root\backend" -PassThru -NoNewWindow

    Write-Host "Starting Vite frontend on http://localhost:5173 ..."
    $procs += Start-Process -FilePath "npm.cmd" -ArgumentList "run dev" -WorkingDirectory "$Root\frontend" -PassThru -NoNewWindow

    Write-Host ""
    Write-Host "FirstNote is running:" -ForegroundColor Green
    Write-Host "  App UI:      http://localhost:5173"
    Write-Host "  Backend API: http://127.0.0.1:8000/docs"
    Write-Host "  Mailpit UI:  http://localhost:8025"
    Write-Host "Press Ctrl+C to stop all services."

    while ($true) {
        Start-Sleep -Seconds 2
        foreach ($p in $procs) {
            if ($p.HasExited) {
                throw "Process $($p.ProcessName) exited unexpectedly with code $($p.ExitCode)."
            }
        }
    }
} finally {
    foreach ($p in $procs) {
        if ($p -and -not $p.HasExited) {
            Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
        }
    }
}
