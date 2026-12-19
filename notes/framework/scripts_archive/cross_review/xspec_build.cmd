@echo off
rem Builds the engine and its spectrum checks (release, Ninja) from a folder of the sources into
rem %LOCALAPPDATA%\soundcard-engine-build\xspec2-engine. Argument: the sources' root.
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set SRC=%~1
set OUT=%LOCALAPPDATA%\soundcard-engine-build
if not exist "%OUT%\xspec2-engine\build.ninja" cmake -S "%SRC%\engine" -B "%OUT%\xspec2-engine" -G Ninja -DCMAKE_BUILD_TYPE=Release >nul
cmake --build "%OUT%\xspec2-engine" --target engine core_checks dsp_checks spectrum_extras_checks triggered_average_checks
