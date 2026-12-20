@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" launch.py
    goto finish
)
for %%V in (3.12 3.13 3.11) do (
    py -%%V -V >nul 2>nul
    if not errorlevel 1 (
        py -%%V launch.py
        goto finish
    )
)
python launch.py
:finish
if errorlevel 1 pause
