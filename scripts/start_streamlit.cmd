@echo off
setlocal

cd /d "%~dp0.."
set "PYTHONPATH=%CD%;%CD%\agent_workflow"
set "START_PORT=8502"
set "MAX_PORT=8510"

if exist ".env" (
    for /f "usebackq eol=# tokens=1,* delims==" %%A in (".env") do (
        if not "%%A"=="" set "%%A=%%B"
    )
)

set "PORT=%START_PORT%"

:find_port
netstat -ano | findstr /R /C:":%PORT% .*LISTENING" >nul
if errorlevel 1 goto run_streamlit
echo Port %PORT% is already in use.
set /a PORT+=1
if %PORT% LEQ %MAX_PORT% goto find_port

echo No free Streamlit port found from %START_PORT% to %MAX_PORT%.
echo Close old Streamlit windows or set START_PORT/MAX_PORT in scripts/start_streamlit.cmd.
exit /b 1

:run_streamlit
echo Starting Streamlit at http://127.0.0.1:%PORT%
".venv\Scripts\python.exe" -m streamlit run frontend/app.py --server.port %PORT% --server.headless true --global.developmentMode false
