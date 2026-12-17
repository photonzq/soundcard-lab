@echo off
rem Builds the engine with its diagnostics and the compiled gateway with its checks and the recorder, release, into
rem %LOCALAPPDATA%\soundcard-engine-build\rec-trigger-engine and rec-trigger-gateway. Argument: the repository root.
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set ROOT=%~1
set OUT=%LOCALAPPDATA%\soundcard-engine-build
if not exist "%OUT%\rec-trigger-engine\build.ninja" cmake -S "%ROOT%\engine" -B "%OUT%\rec-trigger-engine" -G Ninja -DCMAKE_BUILD_TYPE=Release >nul
cmake --build "%OUT%\rec-trigger-engine" --target engine diagnostics
if errorlevel 1 exit /b 1
if not exist "%OUT%\rec-trigger-gateway\build.ninja" cmake -S "%ROOT%\gateway" -B "%OUT%\rec-trigger-gateway" -G Ninja -DCMAKE_BUILD_TYPE=Release >nul
cmake --build "%OUT%\rec-trigger-gateway" --target gateway recorder gateway_checks
