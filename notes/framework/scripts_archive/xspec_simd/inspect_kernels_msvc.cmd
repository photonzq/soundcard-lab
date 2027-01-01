@echo off
rem The machine code of the cross-spectrum's accumulation kernels as MSVC built them (framework_plan.md, Section 182):
rem the disassembly of engine\src\vector_kernels.cpp's object file from a build folder (as build_checks_windows.cmd
rem makes it), written into the folder given (a scratch folder), then the kernels' floating-point instructions counted
rem by mnemonic with count_kernel_instructions.py, which stands beside this script.
rem Usage: inspect_kernels_msvc.cmd <build folder> <scratch folder>
setlocal
set "BUILD=%~1"
set "OUT=%~2"
rem vcvars64.bat runs vswhere.exe by name, so its folder goes on PATH first (as packaging\build_package_windows.cmd does)
set "PATH=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer;%PATH%"
for /f "usebackq tokens=*" %%i in (`vswhere.exe -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
if not exist "%OUT%" mkdir "%OUT%"
dumpbin /nologo /disasm "%BUILD%\CMakeFiles\engine_core.dir\src\vector_kernels.cpp.obj" > "%OUT%\vector_kernels_msvc.dis" || exit /b 1
"C:\ProgramData\anaconda3\python.exe" "%~dp0count_kernel_instructions.py" "%OUT%\vector_kernels_msvc.dis"
endlocal
