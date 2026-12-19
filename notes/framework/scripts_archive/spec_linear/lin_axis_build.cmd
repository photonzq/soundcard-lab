@echo off
rem Builds the engine with its diagnostics and the gateway with its check programs (release, Ninja, the default
rem transforms) from a folder of the sources, inside the Visual Studio x64 developer environment, into
rem %LOCALAPPDATA%\soundcard-engine-build\lin-axis-eng and ...\lin-axis-gw, away from the presets' folders that the
rem shared checkout uses. Usage: lin_axis_build.cmd <sources root> [engine|gateway|both]
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
set SRC=%~1
set WHAT=%2
if "%WHAT%"=="" set WHAT=both
set ENG=%LOCALAPPDATA%\soundcard-engine-build\lin-axis-eng
set GW=%LOCALAPPDATA%\soundcard-engine-build\lin-axis-gw
if "%WHAT%"=="gateway" goto gateway
if not exist "%ENG%\build.ninja" cmake -S "%SRC%\engine" -B "%ENG%" -G Ninja -DCMAKE_BUILD_TYPE=Release || exit /b 1
cmake --build "%ENG%" --target engine diagnostics || exit /b 1
if "%WHAT%"=="engine" exit /b 0
:gateway
if not exist "%GW%\build.ninja" cmake -S "%SRC%\gateway" -B "%GW%" -G Ninja -DCMAKE_BUILD_TYPE=Release || exit /b 1
cmake --build "%GW%" --target gateway recorder gateway_checks || exit /b 1
