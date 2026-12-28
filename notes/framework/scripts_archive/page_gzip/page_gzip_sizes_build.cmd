@echo off
rem Builds page_gzip_sizes.exe (beside this script's sources, into the output folder given) from page_gzip_sizes.cpp
rem and the gateway's page_gzip.cpp with the static zlib-ng in %USERPROFILE%\soundcard-deps\install\zlib-ng, with
rem Visual Studio's C++ tools found as packaging\build_package_windows.cmd finds them, then runs it on the pages'
rem folder into <output folder>\sizes.tsv (framework_plan.md, Section 43.3, item 2).
rem Usage: page_gzip_sizes_build.cmd <repository root> <output folder>
setlocal
set "SRC=%~1"
set "OUT=%~2"
set "ZNG=%USERPROFILE%\soundcard-deps\install\zlib-ng"
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VSDIR="
if exist "%VSWHERE%" for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -prerelease -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
if not defined VSDIR (echo Visual Studio with its C++ tools was not found & exit /b 1)
set "PATH=%PATH%;%ProgramFiles(x86)%\Microsoft Visual Studio\Installer"
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
if not exist "%OUT%" mkdir "%OUT%"
cl /nologo /O2 /EHsc /std:c++17 /MD /DSCM_ZLIBNG /I "%SRC%\gateway\src" /I "%ZNG%\include" "%~dp0page_gzip_sizes.cpp" "%SRC%\gateway\src\page_gzip.cpp" "%ZNG%\lib\zlibstatic-ng.lib" /Fe"%OUT%\page_gzip_sizes.exe" /Fo"%OUT%\\" > "%OUT%\build.log" 2>&1 || (echo build failed & type "%OUT%\build.log" & exit /b 1)
"%OUT%\page_gzip_sizes.exe" "%SRC%\frontend\web" > "%OUT%\sizes.tsv" || exit /b 1
echo wrote %OUT%\sizes.tsv
