@echo off
rem The Windows package of the fft-library branch, in a build folder of its own (not the shared package-build folder).
rem %1: the source (the clone), %2: the build folder
setlocal
set "SRC=%~1"
set "BUILD=%~2"
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VSDIR="
for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -prerelease -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
set "PATH=%PATH%;%ProgramFiles(x86)%\Microsoft Visual Studio\Installer"
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
cd /d "%SRC%" || exit /b 1
cmake --preset package-windows -B "%BUILD%" || exit /b 1
cmake --build "%BUILD%" || exit /b 1
cmake --build "%BUILD%" --target package || exit /b 1
echo PACKAGE-BUILD-DONE
