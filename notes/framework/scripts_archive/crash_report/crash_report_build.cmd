@echo off
rem Builds the engine and the gateway with its checks (release, Ninja) from a folder of the sources into
rem %LOCALAPPDATA%\soundcard-engine-build\crash-report-engine and crash-report-gateway. Argument: the sources' root.
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set SRC=%~1
set OUT=%LOCALAPPDATA%\soundcard-engine-build
if not exist "%OUT%\crash-report-engine\build.ninja" cmake -S "%SRC%\engine" -B "%OUT%\crash-report-engine" -G Ninja -DCMAKE_BUILD_TYPE=Release >nul
cmake --build "%OUT%\crash-report-engine" --target engine
if errorlevel 1 exit /b 1
if not exist "%OUT%\crash-report-gateway\build.ninja" cmake -S "%SRC%\gateway" -B "%OUT%\crash-report-gateway" -G Ninja -DCMAKE_BUILD_TYPE=Release >nul
cmake --build "%OUT%\crash-report-gateway" --target gateway recorder gateway_checks
