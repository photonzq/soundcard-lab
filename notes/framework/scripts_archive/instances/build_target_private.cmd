@echo off
rem Builds one target, such as an engine diagnostic (platform_checks), in a build folder that build_package_private.cmd
rem made, with Visual Studio's environment as that script sets it.
rem Usage: build_target_private.cmd <build folder> <target>
setlocal
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VSDIR="
if exist "%VSWHERE%" for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -prerelease -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
if not defined VSDIR (echo Visual Studio with its C++ tools was not found & exit /b 1)
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
cmake --build "%~1" --target %2 || exit /b 1
