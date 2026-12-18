@echo off
rem Builds crash_kinds.exe with the repository's crash report as the release builds are (MSVC: /O2 /Ob2 /DNDEBUG /MD,
rem no debug information) into the folder given. Arguments: the repository root and an output folder.
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set ROOT=%~1
set OUT=%~2
if not exist "%OUT%" mkdir "%OUT%"
cl /nologo /O2 /Ob2 /DNDEBUG /MD /EHsc /std:c++20 /I"%ROOT%\engine\src" "%~dp0crash_kinds.cpp" "%ROOT%\engine\src\crash_report.cpp" /Fo"%OUT%\\" /Fe"%OUT%\crash_kinds.exe"
