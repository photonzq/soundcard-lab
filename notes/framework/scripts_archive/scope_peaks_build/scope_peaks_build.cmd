@echo off
rem Builds the engine with the check programs this work changes (core_checks, triggered_average_checks, meters_checks,
rem command_checks) and the gateway with its check programs (release, Ninja), from a folder of the sources into
rem %LOCALAPPDATA%\soundcard-engine-build\scopepeaks-engine and scopepeaks-gateway (framework_plan.md, Section
rem 155.11). Argument: the sources' root.
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set SRC=%~1
set OUT=%LOCALAPPDATA%\soundcard-engine-build
if not exist "%OUT%\scopepeaks-engine\build.ninja" cmake -S "%SRC%\engine" -B "%OUT%\scopepeaks-engine" -G Ninja -DCMAKE_BUILD_TYPE=Release >nul
cmake --build "%OUT%\scopepeaks-engine" --target engine core_checks triggered_average_checks meters_checks command_checks
if errorlevel 1 exit /b 1
if not exist "%OUT%\scopepeaks-gateway\build.ninja" cmake -S "%SRC%\gateway" -B "%OUT%\scopepeaks-gateway" -G Ninja -DCMAKE_BUILD_TYPE=Release >nul
cmake --build "%OUT%\scopepeaks-gateway" --target gateway gateway_checks
