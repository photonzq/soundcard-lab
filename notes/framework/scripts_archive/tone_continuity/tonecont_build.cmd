@echo off
rem Builds the engine and its command checks, and the gateway and its check programs (release, Ninja), from a folder of
rem the sources into %LOCALAPPDATA%\soundcard-engine-build\tonecont-engine and tonecont-gateway. Argument: the
rem sources' root.
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set SRC=%~1
set OUT=%LOCALAPPDATA%\soundcard-engine-build
if not exist "%OUT%\tonecont-engine\build.ninja" cmake -S "%SRC%\engine" -B "%OUT%\tonecont-engine" -G Ninja -DCMAKE_BUILD_TYPE=Release >nul
cmake --build "%OUT%\tonecont-engine" --target engine command_checks
if errorlevel 1 exit /b 1
if not exist "%OUT%\tonecont-gateway\build.ninja" cmake -S "%SRC%\gateway" -B "%OUT%\tonecont-gateway" -G Ninja -DCMAKE_BUILD_TYPE=Release >nul
cmake --build "%OUT%\tonecont-gateway" --target gateway gateway_checks
