@echo off
rem Builds the Windows package (notes/framework/framework_plan.md, Section 38): the engine, the gateway, the recorder and
rem the launcher with the static runtime and static HDF5, then soundcardlab-<version>-windows-x64.zip in the build folder
rem %USERPROFILE%\soundcard-package-build\windows. Run packaging\build_deps_windows.cmd once before, for HDF5 and zlib.
rem Needs Visual Studio's C++ tools, CMake and Ninja.
setlocal
set VCVARS=C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat
if not exist "%VCVARS%" set VCVARS=C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat
call "%VCVARS%" >nul || exit /b 1
cd /d "%~dp0.." || exit /b 1
cmake --preset package-windows || exit /b 1
cmake --build --preset package-windows || exit /b 1
cmake --build --preset package-windows --target package || exit /b 1
