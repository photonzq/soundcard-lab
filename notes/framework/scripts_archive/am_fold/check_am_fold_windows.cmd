@echo off
rem Builds and runs, on this computer, the check programs that the fix for amplitude modulation of a wave touches
rem (framework_plan.md, Section 129): the engine's mod_checks, dsp_checks and command_checks, and the gateway's
rem genmod_check, preset_check and gen_check, each in a build folder of its own (never the permanent build), with Visual
rem Studio's C++ tools found as packaging\build_package_windows.cmd finds them. Each program's output goes to
rem <log folder>\<name>.log; the last line says how many failed.
rem Usage: check_am_fold_windows.cmd <repository root> <engine build folder> <gateway build folder> <log folder>
setlocal EnableDelayedExpansion
set "SRC=%~1"
set "EB=%~2"
set "GB=%~3"
set "LOGS=%~4"
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VSDIR="
if exist "%VSWHERE%" for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -prerelease -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
if not defined VSDIR (echo Visual Studio with its C++ tools was not found & exit /b 1)
set "PATH=%PATH%;%ProgramFiles(x86)%\Microsoft Visual Studio\Installer"
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
if not exist "%LOGS%" mkdir "%LOGS%"
cmake -S "%SRC%\engine" -B "%EB%" -G Ninja -DCMAKE_BUILD_TYPE=Release -DENGINE_FFTW=OFF -DENGINE_MKL=OFF > "%LOGS%\engine-configure.log" 2>&1 || (echo engine configure failed & exit /b 1)
cmake --build "%EB%" --target mod_checks dsp_checks command_checks > "%LOGS%\engine-build.log" 2>&1 || (echo engine build failed, see engine-build.log & exit /b 1)
cmake -S "%SRC%\gateway" -B "%GB%" -G Ninja -DCMAKE_BUILD_TYPE=Release > "%LOGS%\gateway-configure.log" 2>&1 || (echo gateway configure failed & exit /b 1)
cmake --build "%GB%" --target genmod_check preset_check gen_check > "%LOGS%\gateway-build.log" 2>&1 || (echo gateway build failed, see gateway-build.log & exit /b 1)
set FAILED=0
for %%p in (mod_checks dsp_checks command_checks) do (
    "%EB%\%%p.exe" > "%LOGS%\%%p.log" 2>&1
    if errorlevel 1 (set /a FAILED+=1 & echo %%p FAILED) else (echo %%p passed)
)
for %%p in (genmod_check preset_check gen_check) do (
    "%GB%\%%p.exe" > "%LOGS%\%%p.log" 2>&1
    if errorlevel 1 (set /a FAILED+=1 & echo %%p FAILED) else (echo %%p passed)
)
echo !FAILED! program^(s^) failed
exit /b !FAILED!
