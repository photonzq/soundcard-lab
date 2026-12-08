@echo off
rem Runs a command inside the Visual Studio 2026 x64 developer environment, from the engine folder.
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
cd /d "engine" || exit /b 1
%*
