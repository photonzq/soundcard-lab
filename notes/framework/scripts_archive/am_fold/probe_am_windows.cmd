@echo off
rem Builds engine_core from a source tree into a build folder of its own (never the permanent build), then the probe
rem named beside this script against it, with Visual Studio's C++ tools found as packaging\build_package_windows.cmd
rem finds them, and runs it with the output folder (plan Section 129).
rem Usage: probe_am_windows.cmd <repository root> <build folder> <probe .cpp name> <output folder> [probe argument]
rem (am_fold_probe.cpp takes `harmonic` to play the modulated wave from its harmonics, as code 88 does since the fix)
setlocal
set "SRC=%~1"
set "OUT=%~2"
set "PROBE=%~3"
set "DATA=%~4"
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VSDIR="
if exist "%VSWHERE%" for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -prerelease -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
if not defined VSDIR (echo Visual Studio with its C++ tools was not found & exit /b 1)
set "PATH=%PATH%;%ProgramFiles(x86)%\Microsoft Visual Studio\Installer"
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
if not exist "%OUT%" mkdir "%OUT%"
if not exist "%DATA%" mkdir "%DATA%"
cmake -S "%SRC%\engine" -B "%OUT%" -G Ninja -DCMAKE_BUILD_TYPE=Release -DENGINE_FFTW=OFF -DENGINE_MKL=OFF > "%OUT%\configure.log" 2>&1 || (echo configure failed & type "%OUT%\configure.log" & exit /b 1)
cmake --build "%OUT%" --target engine_core > "%OUT%\build.log" 2>&1 || (echo engine_core build failed & type "%OUT%\build.log" & exit /b 1)
cl /nologo /O2 /EHsc /std:c++17 /MD /I "%SRC%\engine\src" "%~dp0%PROBE%" "%OUT%\engine_core.lib" "%OUT%\engine_yyjson.lib" /Fe"%OUT%\probe.exe" /Fo"%OUT%\probe.obj" > "%OUT%\probe-build.log" 2>&1 || (echo probe build failed & type "%OUT%\probe-build.log" & exit /b 1)
"%OUT%\probe.exe" "%DATA%" %5
