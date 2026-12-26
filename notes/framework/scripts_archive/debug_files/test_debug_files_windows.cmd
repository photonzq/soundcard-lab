@echo off
rem Builds the Windows package with the option SCM_DEBUG_FILES on from a source tree into a build folder of its own (not
rem the package scripts' folder), with Visual Studio's C++ tools found as packaging\build_package_windows.cmd finds them:
rem the package, the debug files beside it, and the gateway's crash_report_check, whose copy that crashes on purpose
rem writes its report into <log folder>\crash_report.txt, read with the PDB files beside the programs in the build tree
rem (framework_plan.md, Section 43.3, item 5).
rem Usage: test_debug_files_windows.cmd <source tree> <build folder> <log folder>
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
cmake --preset package-windows -B "%OUT%" -DSCM_DEBUG_FILES=ON > "%LOGS%\configure.log" 2>&1 || (echo configure failed & exit /b 1)
cmake --build "%OUT%" > "%LOGS%\build.log" 2>&1 || (echo build failed & exit /b 1)
cmake --build "%OUT%" --target package > "%LOGS%\package.log" 2>&1 || (echo package failed & exit /b 1)
cmake --build "%OUT%" --target debug_files > "%LOGS%\debug_files.log" 2>&1 || (echo debug_files failed & exit /b 1)
cmake --build "%OUT%" --target crash_report_check > "%LOGS%\crash_check_build.log" 2>&1 || (echo crash_report_check build failed & exit /b 1)
"%OUT%\gateway\crash_report_check.exe" crash > "%LOGS%\crash_report.txt" 2>&1
echo done
