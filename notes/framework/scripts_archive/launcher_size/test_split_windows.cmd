@echo off
rem The launcher's split from the engine's processing core (framework_plan.md, Section 43.3, item 4) built on Windows
rem from a source tree into a build folder of its own, with Visual Studio's C++ tools found as
rem packaging\build_package_windows.cmd finds them: the package, the engine diagnostics that link engine_platform
rem (platform_checks, layout_dump), platform_checks run, the launcher's --version and its size.
rem Usage: test_split_windows.cmd <source tree> <build folder> <log folder>
setlocal
set "SRC=%~1"
set "OUT=%~2"
set "LOGS=%~3"
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VSDIR="
if exist "%VSWHERE%" for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -prerelease -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
if not defined VSDIR (echo Visual Studio with its C++ tools was not found & exit /b 1)
set "PATH=%PATH%;%ProgramFiles(x86)%\Microsoft Visual Studio\Installer"
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
if not exist "%LOGS%" mkdir "%LOGS%"
cd /d "%SRC%" || exit /b 1
cmake --preset package-windows -B "%OUT%" > "%LOGS%\configure.log" 2>&1 || (echo configure failed & exit /b 1)
cmake --build "%OUT%" > "%LOGS%\build.log" 2>&1 || (echo build failed & exit /b 1)
cmake --build "%OUT%" --target package > "%LOGS%\package.log" 2>&1 || (echo package failed & exit /b 1)
cmake --build "%OUT%" --target platform_checks layout_dump > "%LOGS%\diag-build.log" 2>&1 || (echo diagnostics build failed & exit /b 1)
"%OUT%\platform_checks.exe" > "%LOGS%\platform_checks.log" 2>&1
echo platform_checks exit %errorlevel%
"%OUT%\launcher\soundcardlab.exe" --version
for %%f in ("%OUT%\launcher\soundcardlab.exe") do echo launcher: %%~zf bytes
echo done
