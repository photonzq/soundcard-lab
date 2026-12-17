@echo off
rem Builds the compiled gateway with its checks of the repository given as the first argument, release, in a build folder
rem of its own, %LOCALAPPDATA%\soundcard-engine-build\fra-norm-gateway, so that the shared builds and any program running
rem from them are left alone (the FRA history's 1k Norm switch, framework_plan.md, Section 88; the engine is unchanged).
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
set G=%LOCALAPPDATA%\soundcard-engine-build\fra-norm-gateway
if not exist "%G%\build.ninja" cmake -S "%~1\gateway" -B "%G%" -G Ninja -DCMAKE_BUILD_TYPE=Release 2>&1 || exit /b 1
cmake --build "%G%" --target gateway_checks 2>&1 || exit /b 1
echo built
