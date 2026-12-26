@echo off
rem ============================================================
rem  Arknights Stronghold Protocol - Coop (Ultimate) Full-Auto Loop
rem  Launcher: ws_coop_loop.py (MuMu display-2 touch fix + coop lobby loop)
rem ============================================================
cd /d "%~dp0"
"%~dp0runtime\python\python.exe" -X utf8 -s -E "%~dp0ws_coop_loop.py" %*
echo.
echo [ws_coop_loop] exited with code %errorlevel%
pause