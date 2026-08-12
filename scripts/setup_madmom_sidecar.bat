@echo off
REM Build (or verify) the madmom sidecar venv used by songbrain/grids.py.
REM Pure ASCII on purpose - cmd.exe mangles unicode in .bat comments.
REM
REM madmom needs numpy<2; the main venv is on numpy 2.x for torch/librosa, so
REM madmom lives in its own interpreter (.venv-mm) and is driven over a
REM subprocess boundary. The real recipe and every pin lives in the .py.
REM
REM Usage:  scripts\setup_madmom_sidecar.bat            build if missing
REM         scripts\setup_madmom_sidecar.bat --check    verify only
REM         scripts\setup_madmom_sidecar.bat --force    rebuild from scratch
setlocal
cd /d "%~dp0.."
".venv\Scripts\python.exe" "scripts\setup_madmom_sidecar.py" %*
exit /b %ERRORLEVEL%
