@echo off
REM ====================================================================
REM retrain_v3.bat - the SONGBRAIN v3 training chain (Team S6).
REM Contract: SONGBRAIN.md section 6.  Evidence: docs/research/R3, R5.
REM
REM   1/3  resalience  - re-clip every auto session's label_strengths to the
REM                      new SALIENCE_FLOOR straight from the cached
REM                      teacher_flux.npz. NO demucs, NO audio decode:
REM                      seconds for the whole library, not the ~15 h a
REM                      full --relabel re-pass costs.
REM   2/3  retrain     - the overnight.bat proven settings (60 epochs,
REM                      64 channels, 6 blocks, 0.1 val split). ~25 min CPU.
REM                      The drop head enables itself once SongBrain has
REM                      written >= DROP_HEAD_MIN_LABELS slam labels; below
REM                      that it is REFUSED, not warned about.
REM   3/3  engine A/B  - flux vs NN on a SUBSET of the checkpoint's held-out
REM                      songs (a full pass is ~3 h; the subset is ~1 min a
REM                      song). logs\v3_3_ab.log carries the VERDICT line.
REM
REM Usage:   scripts\retrain_v3.bat          (default: 8-song A/B subset)
REM          scripts\retrain_v3.bat 16       (wider A/B, slower)
REM          scripts\retrain_v3.bat 0        (every held-out song, ~3 h)
REM
REM Run from the repo root.  Safe to re-run: stage 1 skips sessions already
REM at the current floor, stage 2 always retrains from scratch.
REM NOTE: keep this file pure ASCII - cmd.exe mangles unicode comments.
REM ====================================================================
setlocal
set ABLIMIT=%1
if "%ABLIMIT%"=="" set ABLIMIT=8
set PY=.venv\Scripts\python.exe
set PYTHONIOENCODING=utf-8

if not exist %PY% (
    echo ERROR: %PY% not found - run this from the repo root.
    exit /b 1
)
if not exist logs mkdir logs

echo [%time%] STAGE 1/3 - resalience from cached stem flux ... logs\v3_1_resalience.log
%PY% autolabel.py --resalience > logs\v3_1_resalience.log 2>&1
if errorlevel 1 goto :fail

echo [%time%] STAGE 2/3 - retrain the student ... logs\v3_2_train.log
%PY% train_model.py --epochs 60 --channels 64 --blocks 6 --val-split 0.1 > logs\v3_2_train.log 2>&1
if errorlevel 1 goto :fail

echo [%time%] STAGE 3/3 - engine A/B subset (%ABLIMIT% songs) ... logs\v3_3_ab.log
%PY% scripts\eval_subset.py --limit %ABLIMIT% --out logs\ab_subset > logs\v3_3_subset.log 2>&1
if errorlevel 1 goto :fail
%PY% eval_engines.py --data-dir logs\ab_subset > logs\v3_3_ab.log 2>&1
if errorlevel 1 goto :fail

echo [%time%] ALL DONE.
echo   - salience floor:    findstr /C:"Resalienced" logs\v3_1_resalience.log
echo   - drop-label counts: findstr /C:"drop" logs\v3_2_train.log
echo   - training summary:  tail of logs\v3_2_train.log
echo   - engine verdict:    findstr VERDICT logs\v3_3_ab.log
findstr /C:"Resalienced" logs\v3_1_resalience.log
findstr /C:"Calibrated thresholds" logs\v3_2_train.log
findstr /C:"VERDICT" logs\v3_3_ab.log
echo.
echo REMINDER: NN_DROP_THRESHOLD stays None until eval_drops beats the
echo           heuristic on held-out songs (SONGBRAIN.md section 6.3).
goto :eof

:fail
echo [%time%] FAILED - check the most recent log in logs\
exit /b 1
