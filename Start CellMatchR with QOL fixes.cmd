@echo off
rem Windows: double-click to open CellMatchR with the Sriram QOL fixes plugin.
rem Finds the CellMatchR folder (asked once, then remembered) and CellMatchR's Python, then runs start_qol.py, which is
rem next to this file. Nothing in the CellMatchR folder is changed, and CellMatchR's normal shortcut still opens plain
rem CellMatchR. The settings below are the ones CellMatchR's own run-windows.cmd uses (version of 16 Dec 2026).
rem Written by Claude (AI) for P36, 17 Dec 2026.
setlocal
set "here=%~dp0"
set "memo=%USERPROFILE%\.cellmatchr\sriram_qol_cellmatchr_dir.txt"
set "repo=%CELLMATCHR_DIR%"
if not defined repo if exist "%memo%" set /p repo=<"%memo%"
if defined repo if exist "%repo%\cellmatchr\launcher.py" goto :found
echo Drag the CellMatchR folder (the one containing run-windows.cmd) into this window, then press Enter.
set "repo="
set /p "repo=Folder: "
if not defined repo goto :nofolder
set "repo=%repo:"=%"
if not exist "%repo%\cellmatchr\launcher.py" goto :nofolder
:found
if not exist "%USERPROFILE%\.cellmatchr" mkdir "%USERPROFILE%\.cellmatchr"
>"%memo%" echo %repo%

set "runtime=%SystemDrive%\CellMatchR"
if defined CELLMATCHR_WINDOWS_RUNTIME set "runtime=%CELLMATCHR_WINDOWS_RUNTIME%"
set "mamba=%runtime%\Library\bin\micromamba.exe"
set "prefix=%runtime%\CellMatchR-win-env"
if not exist "%mamba%" goto :noruntime
if not exist "%prefix%\python.exe" goto :noruntime

set "MAMBA_ROOT_PREFIX=%runtime%"
set "QT_API=pyqt5"
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
set "CELLMATCHR_MANAGED_RUNTIME=1"
set "PYTHONPATH=%repo%"
if defined CELLMATCHR_WINDOWS_STARDIST set "PYTHONPATH=%PYTHONPATH%;%CELLMATCHR_WINDOWS_STARDIST%"
if not defined MICROSAM_CACHEDIR set "MICROSAM_CACHEDIR=%runtime%\model-cache\micro-sam"
if not defined CELLPOSE_LOCAL_MODELS_PATH set "CELLPOSE_LOCAL_MODELS_PATH=%runtime%\model-cache\cellpose"

echo CellMatchR: %repo%
echo Keep this window open while you work.
pushd "%repo%" || goto :nofolder
"%mamba%" --no-rc run --prefix "%prefix%" python -u "%here%start_qol.py" "%repo%"
set "result=%errorlevel%"
popd
if not "%result%"=="0" (
    echo.
    echo CellMatchR stopped with code %result%.
    pause
)
exit /b %result%

:nofolder
echo ERROR: that folder does not contain cellmatchr\launcher.py. Open this file again to retry.
pause
exit /b 1
:noruntime
echo ERROR: CellMatchR's Python was not found in "%runtime%".
echo If CellMatchR was set up in another place, set CELLMATCHR_WINDOWS_RUNTIME to that folder and try again.
pause
exit /b 1
