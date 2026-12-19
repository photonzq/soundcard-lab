@echo off
rem Builds the gateway and its calibration check (release, Ninja) from a folder of the sources into
rem %LOCALAPPDATA%\soundcard-engine-build\cal-average-gateway. Argument: the sources' root.
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set SRC=%~1
set OUT=%LOCALAPPDATA%\soundcard-engine-build
if not exist "%OUT%\cal-average-gateway\build.ninja" cmake -S "%SRC%\gateway" -B "%OUT%\cal-average-gateway" -G Ninja -DCMAKE_BUILD_TYPE=Release >nul
cmake --build "%OUT%\cal-average-gateway" --target gateway calibration_check
