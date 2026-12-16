@echo off
rem Builds the engine (with its diagnostics, target diagnostics) and the compiled gateway (with its checks) of the repository given as the
rem first argument, release, each in a build folder of its own, %LOCALAPPDATA%\soundcard-engine-build\single-persist-engine
rem and single-persist-gateway, so that the shared builds and any program running from them are left alone (single traces
rem building up in the scope's persistence, framework_plan.md, Section 81.4).
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
set E=%LOCALAPPDATA%\soundcard-engine-build\single-persist-engine
set G=%LOCALAPPDATA%\soundcard-engine-build\single-persist-gateway
if not exist "%E%\build.ninja" cmake -S "%~1\engine" -B "%E%" -G Ninja -DCMAKE_BUILD_TYPE=Release 2>&1 || exit /b 1
cmake --build "%E%" 2>&1 || exit /b 1
cmake --build "%E%" --target diagnostics 2>&1 || exit /b 1
if not exist "%G%\build.ninja" cmake -S "%~1\gateway" -B "%G%" -G Ninja -DCMAKE_BUILD_TYPE=Release 2>&1 || exit /b 1
cmake --build "%G%" 2>&1 || exit /b 1
cmake --build "%G%" --target gateway_checks 2>&1 || exit /b 1
echo built
