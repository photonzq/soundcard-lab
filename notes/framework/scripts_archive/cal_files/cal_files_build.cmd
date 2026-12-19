@echo off
rem Builds the gateway and its check programs (release, Ninja) from a folder of the sources into
rem %LOCALAPPDATA%\soundcard-engine-build\cal-files-gateway. Argument: the sources' root.
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set SRC=%~1
set OUT=%LOCALAPPDATA%\soundcard-engine-build
if not exist "%OUT%\cal-files-gateway\build.ninja" cmake -S "%SRC%\gateway" -B "%OUT%\cal-files-gateway" -G Ninja -DCMAKE_BUILD_TYPE=Release >nul
cmake --build "%OUT%\cal-files-gateway" --target gateway gateway_checks
