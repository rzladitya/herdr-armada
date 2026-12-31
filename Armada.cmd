@echo off
rem Armada.cmd [session-id]   The ID comes from the New session dialog in Herdr, which also opens the project root.
rem Without one (the atlas command) the project is looked up from the folder the terminal is in.
setlocal DisableDelayedExpansion
set "MISSION_PROJECT=%CD%"
set "MISSION_RUN=%RANDOM%-%RANDOM%-%RANDOM%-%RANDOM%"
set "MISSION_FIND=1"
if not "%~1"=="" set "MISSION_RUN=%~1"
if not "%~1"=="" set "MISSION_FIND="
set "MISSION_BOARD_SCRIPT=%~dp0herdr\mission-desk\board.py"
if not exist "%MISSION_BOARD_SCRIPT%" exit /b 2
if not "%CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH%"=="1" if not "%CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH%"=="0" set "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=2"
if not "%CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS%"=="1" if not "%CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS%"=="2" if not "%CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS%"=="0" set "CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS=3"
rem A role in another agent code reports back through one command that may take up to 30 minutes.
if not defined BASH_MAX_TIMEOUT_MS set "BASH_MAX_TIMEOUT_MS=1920000"
rem The catalog folder is immutable, so later Agent Manager edits cannot reach a running session.
set "MISSION_CATALOG="
set "MISSION_UP="
for /f "usebackq tokens=1,2" %%D in (`py -3 -I -X utf8 "%~dp0herdr\mission-desk\profiles.py" launch`) do set "MISSION_CATALOG=%%D"& set "MISSION_UP=%%E"
if not defined MISSION_UP goto failed
cd /d "%MISSION_UP%" || goto failed
set "MISSION_PROJECT=%CD%"
set "MISSION_CATALOGS=%USERPROFILE%\.herdr-mission\catalogs"
if defined MISSION_BOARD_DATA set "MISSION_CATALOGS=%MISSION_BOARD_DATA%\catalogs"
if not exist "%MISSION_CATALOGS%\%MISSION_CATALOG%\agents\lead.md" goto failed
call claude --plugin-dir "%MISSION_CATALOGS%\%MISSION_CATALOG%" --agent mission:lead
set "MISSION_EXIT=%ERRORLEVEL%"
rem Claude reports its own end, except when it never started or was killed. This terminal is no longer Atlas either way.
echo {"hook_event_name":"SessionEnd","reason":"other"}| py -3 -I -X utf8 "%MISSION_BOARD_SCRIPT%" --hook
exit /b %MISSION_EXIT%
:failed
echo Armada tidak dibuka.
pause
exit /b 3
