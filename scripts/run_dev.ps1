$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

.\scripts\setup_env.ps1

$env:PYTHONPATH = "$ProjectRoot;$ProjectRoot\agent_workflow"
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.port 8501 --server.headless true --global.developmentMode=false
