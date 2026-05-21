# MS Alarms — local-dev launcher.
# Opens 4 PowerShell windows, one per service. Close any window or Ctrl+C
# to stop that service. Run me from anywhere with:
#
#   powershell -ExecutionPolicy Bypass -File C:\Users\jvrbanjac\ms-alarms-app\start.ps1
#
# Grafana tokens and other secrets live in api\.env — edit that file to update them.

$root = "C:\Users\jvrbanjac\ms-alarms-app"
$py   = Join-Path $root ".venv\Scripts\python.exe"

if (-not (Test-Path $py)) {
    Write-Error "Python venv missing. Run: python -m venv $root\.venv && $root\.venv\Scripts\pip install -e $root\api"
    exit 1
}

# 1. Mock MCP on :9000
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "`$Host.UI.RawUI.WindowTitle='mock-mcp :9000'; cd '$root\mock-mcp'; & '$py' -m uvicorn server:app --host 127.0.0.1 --port 9000 --log-level warning"
)

# 2. Prometheus MCP on :9100
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "`$Host.UI.RawUI.WindowTitle='prometheus-mcp :9100'; cd '$root\prometheus-mcp'; & '$py' -m uvicorn server:app --host 127.0.0.1 --port 9100 --log-level warning"
)

# 3. API on :8000 — tokens loaded from api\.env automatically
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "`$Host.UI.RawUI.WindowTitle='api :8000'; cd '$root\api'; & '$py' -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --log-level info"
)

# 4. Web (Vite) on :3030
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "`$Host.UI.RawUI.WindowTitle='web :3030'; cd '$root\web'; `$env:VITE_API_BASE='http://localhost:8000'; npm run dev -- --host 127.0.0.1 --port 3030"
)

Write-Host ""
Write-Host "Started 4 services in separate windows:"
Write-Host "  Web            -> http://localhost:3030"
Write-Host "  API            -> http://localhost:8000"
Write-Host "  Mock MCP       -> http://localhost:9000"
Write-Host "  Prometheus MCP -> http://localhost:9100"
Write-Host ""
Write-Host "App is ready immediately. Data fills in over the first ~30s as the background poll completes."
Write-Host "Close a service: Ctrl+C inside its window, or just close the window."
