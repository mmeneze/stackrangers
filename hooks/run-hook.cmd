: << 'CMDBLOCK'
@echo off
REM run-hook.cmd: runs a StackRangers Python script with the first Python 3.8+ that works.
REM
REM Polyglot: cmd.exe runs this batch half (":" lines are labels to cmd); bash and sh read
REM the batch half as a heredoc and run the Unix half at the end, which hands over to py.sh.
REM Use it where a harness runs hooks through PowerShell or cmd on Windows, with no bash.
REM
REM Usage: run-hook.cmd <script.py> [args...]
REM PY_SH_ON_MISSING: exit code when there is no Python 3.8+ (default 1, and 2 when the
REM script is gate-guard.py: exit 2 blocks the call, so a guard without Python fails closed).
REM
REM Safety: candidates come from where.exe (called by full path) on PATH only, never the
REM current folder, so a repository cannot plant python.bat. Each one is tested by running
REM code (stdin from nul, so the hook input is kept), which rules out the Microsoft Store shortcut. The script runs outside any
REM parenthesized block so its exit code reaches the harness unchanged.

setlocal EnableExtensions DisableDelayedExpansion
set "NoDefaultCurrentDirectoryInExePath=1"
set "PY_EXE="
set "PY_ARGS="
set "PY_PROBE=import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)"
if "%~1"=="" (
  echo run-hook.cmd: missing script name 1>&2
  exit /b 2
)
if not defined SystemRoot goto :nopython

for %%N in (python3.exe python.exe) do if not defined PY_EXE for /f "delims=" %%P in ('"%SystemRoot%\System32\where.exe" $PATH:%%N 2^>nul') do if not defined PY_EXE (
  "%%~fP" -c "%PY_PROBE%" <nul >nul 2>&1 && set "PY_EXE=%%~fP"
)
if not defined PY_EXE for /f "delims=" %%P in ('"%SystemRoot%\System32\where.exe" $PATH:py.exe 2^>nul') do if not defined PY_EXE (
  "%%~fP" -3 -c "%PY_PROBE%" <nul >nul 2>&1 && set "PY_EXE=%%~fP" && set "PY_ARGS=-3"
)
if not defined PY_EXE goto :nopython

"%PY_EXE%" %PY_ARGS% %*
exit /b %ERRORLEVEL%

:nopython
echo StackRangers: no working Python 3.8+ found (tried python3, python and py -3). 1>&2
echo On Windows, install Python from python.org and turn off the Microsoft Store shortcut in 1>&2
echo Settings ^> Apps ^> Advanced app settings ^> App execution aliases. 1>&2
if defined PY_SH_ON_MISSING exit /b %PY_SH_ON_MISSING%
if /i "%~nx1"=="gate-guard.py" exit /b 2
exit /b 1
CMDBLOCK

# Unix half (bash or sh): hand over to py.sh, next to this file.
case "$0" in
  */*|*\\*) dir="${0%[/\\]*}" ;;
  *) dir="." ;;
esac
exec bash "$dir/py.sh" "$@"
