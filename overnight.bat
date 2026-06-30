@echo off
REM ====================================================================
REM overnight.bat - run the full pipeline while you sleep:
REM   1. stem-relabel N songs (true salience labels; resumable)
REM   2. retrain the student (drop head auto-enables)
REM   3. flux-vs-NN engine A/B  ->  logs\3_ab.log has the VERDICT line
REM
REM Usage:   overnight.bat            (default: 110 songs, ~9 h total)
REM          overnight.bat 50         (shorter night)
REM          overnight.bat 0          (relabel EVERYTHING remaining first)
REM
REM Safe to re-run nightly: already-relabeled songs are skipped.
REM NOTE: keep this file pure ASCII - cmd.exe mangles unicode comments.
REM ====================================================================
setlocal
set LIMIT=%1
if "%LIMIT%"=="" set LIMIT=110
set PY=.venv\Scripts\python.exe
set PYTHONIOENCODING=utf-8
if not exist logs mkdir logs

echo [%time%] keeping the PC awake (AC standby timeout = never)
powercfg /change standby-timeout-ac 0

echo [%time%] STAGE 1/3 - stem relabel (limit %LIMIT%) ... logs\1_relabel.log
%PY% autolabel.py --relabel --no-beats --limit %LIMIT% > logs\1_relabel.log 2>&1
if errorlevel 1 goto :fail

echo [%time%] STAGE 2/3 - retrain student ... logs\2_train.log
%PY% train_model.py --epochs 60 --channels 64 --blocks 6 --val-split 0.1 > logs\2_train.log 2>&1
if errorlevel 1 goto :fail

echo [%time%] STAGE 3/3 - engine A/B ... logs\3_ab.log
%PY% eval_engines.py > logs\3_ab.log 2>&1
if errorlevel 1 goto :fail

echo [%time%] ALL DONE.
echo   - training summary:  tail of logs\2_train.log
echo   - engine verdict:    findstr VERDICT logs\3_ab.log
findstr /C:"VERDICT" logs\3_ab.log
goto :eof

:fail
echo [%time%] FAILED - check the most recent log in logs\
exit /b 1
