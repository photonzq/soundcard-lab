@echo off
rem Builds the Windows package of a checkout into a build folder of its own, so that the shared
rem %USERPROFILE%\soundcard-package-build\windows is not configured anew from another copy of the sources: the steps of
rem packaging\build_package_windows.cmd with CMake's -B in place of the preset's folder; the static libraries come from
rem %USERPROFILE%\soundcard-deps\install as there. The zip lands in the build folder.
rem Usage: build_package_private.cmd <checkout> <build folder>
setlocal
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VSDIR="
if exist "%VSWHERE%" for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -prerelease -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
if not defined VSDIR (echo Visual Studio with its C++ tools was not found & exit /b 1)
set "PATH=%PATH%;%ProgramFiles(x86)%\Microsoft Visual Studio\Installer"
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
cd /d "%~1" || exit /b 1
cmake --preset package-windows -B "%~2" || exit /b 1
cmake --build "%~2" || exit /b 1
cmake --build "%~2" --target package || exit /b 1
