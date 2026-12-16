@echo off
rem Builds the compiled gateway (with its checks) of the repository given as the first argument, release, in a build
rem folder of its own, %LOCALAPPDATA%\soundcard-engine-build\fit-readings-gateway, so that the shared builds and any
rem program running from them are left alone (the harmonic fit's readings as meters and trend traces, framework_plan.md,
rem Section 82.6, case A). The engine is not changed and not built.
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
set G=%LOCALAPPDATA%\soundcard-engine-build\fit-readings-gateway
if not exist "%G%\build.ninja" cmake -S "%~1\gateway" -B "%G%" -G Ninja -DCMAKE_BUILD_TYPE=Release 2>&1 || exit /b 1
cmake --build "%G%" 2>&1 || exit /b 1
cmake --build "%G%" --target gateway_checks 2>&1 || exit /b 1
echo built
