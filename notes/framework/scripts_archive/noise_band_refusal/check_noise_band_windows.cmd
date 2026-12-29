@echo off
rem Builds and runs, on this computer, the check programs that the periodic noise's band refusals and the room and STI
rem comment fixes touch (framework_plan.md, Section 106.9): the engine's command_checks and dsp_checks and the gateway's
rem room_acoustics_check and sti_check. The sources are the repository's last commit, exported with git archive into a
rem folder of their own, with the changed files of the working tree copied over it, so that other uncommitted work in
rem the checkout does not enter the build; each program builds in a build folder of its own (never the permanent
rem build), with Visual Studio's C++ tools found as packaging\build_package_windows.cmd finds them. Each program's
rem output goes to <log folder>\<name>.log; the last line says how many failed.
rem Usage: check_noise_band_windows.cmd <repository root> <export folder> <engine build> <gateway build> <log folder>
setlocal EnableDelayedExpansion
set "SRC=%~1"
set "EXP=%~2"
set "EB=%~3"
set "GB=%~4"
set "LOGS=%~5"
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VSDIR="
if exist "%VSWHERE%" for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -prerelease -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
if not defined VSDIR (echo Visual Studio with its C++ tools was not found & exit /b 1)
if not exist "%LOGS%" mkdir "%LOGS%"
if exist "%EXP%" (echo the export folder exists already; give a new one & exit /b 1)
mkdir "%EXP%"
git -C "%SRC%" archive --format=tar -o "%LOGS%\head.tar" HEAD engine gateway packaging frontend || (echo git archive failed & exit /b 1)
tar -x -f "%LOGS%\head.tar" -C "%EXP%" || (echo the export failed & exit /b 1)
for %%f in (engine\src\generator.h engine\src\generator.cpp engine\src\gen_commands.cpp engine\diagnostics\command_checks.cpp gateway\src\room_acoustics.cpp gateway\src\sti.cpp) do (
    copy /y "%SRC%\%%f" "%EXP%\%%f" >nul || (echo copying %%f failed & exit /b 1)
)
set "PATH=%PATH%;%ProgramFiles(x86)%\Microsoft Visual Studio\Installer"
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
cmake -S "%EXP%\engine" -B "%EB%" -G Ninja -DCMAKE_BUILD_TYPE=Release -DENGINE_FFTW=OFF -DENGINE_MKL=OFF > "%LOGS%\engine-configure.log" 2>&1 || (echo engine configure failed & exit /b 1)
cmake --build "%EB%" --target command_checks dsp_checks > "%LOGS%\engine-build.log" 2>&1 || (echo engine build failed, see engine-build.log & exit /b 1)
cmake -S "%EXP%\gateway" -B "%GB%" -G Ninja -DCMAKE_BUILD_TYPE=Release > "%LOGS%\gateway-configure.log" 2>&1 || (echo gateway configure failed & exit /b 1)
cmake --build "%GB%" --target room_acoustics_check sti_check > "%LOGS%\gateway-build.log" 2>&1 || (echo gateway build failed, see gateway-build.log & exit /b 1)
set FAILED=0
for %%p in (command_checks dsp_checks) do (
    "%EB%\%%p.exe" > "%LOGS%\%%p.log" 2>&1
    if errorlevel 1 (set /a FAILED+=1 & echo %%p FAILED) else (echo %%p passed)
)
for %%p in (room_acoustics_check sti_check) do (
    pushd "%GB%"
    "%GB%\%%p.exe" > "%LOGS%\%%p.log" 2>&1
    if errorlevel 1 (set /a FAILED+=1 & echo %%p FAILED) else (echo %%p passed)
    popd
)
echo !FAILED! program^(s^) failed
exit /b !FAILED!
