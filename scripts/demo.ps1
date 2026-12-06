# SciLit - one command to install and start the demo (Windows PowerShell)
#   powershell -ExecutionPolicy Bypass -File scripts\demo.ps1
# Creates .venv if needed, installs SciLit, checks the frozen test files, then opens the interface.
# The Bronze mode works right away; the full mode also needs Ollama with qwen2.5:7b and bespoke-minicheck.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path ".venv")) { python -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install --quiet -e ".[dev]"
& .\.venv\Scripts\python.exe -m scilit.evaluation.frozen check
if (-not (Test-Path "data\index\structure\bm25.pkl")) {
    Write-Host "No index in data\ : build the corpus first (README, 'Rebuild everything')." -ForegroundColor Yellow
    exit 1
}
Start-Process "http://127.0.0.1:8000"
& .\.venv\Scripts\python.exe -m uvicorn scilit.api.main:app --port 8000
