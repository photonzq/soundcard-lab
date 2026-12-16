@echo off
rem Builds the engine's diagnostics of the repository given as the first argument, release, in a build folder of its own,
rem %LOCALAPPDATA%\soundcard-engine-build\hft144d-engine, so that the shared builds are left alone (HFT144D's check in
rem dsp_checks, framework_plan.md, Section 84).
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
set E=%LOCALAPPDATA%\soundcard-engine-build\hft144d-engine
if not exist "%E%\build.ninja" cmake -S "%~1\engine" -B "%E%" -G Ninja -DCMAKE_BUILD_TYPE=Release 2>&1 || exit /b 1
cmake --build "%E%" --target dsp_checks 2>&1 || exit /b 1
echo built
