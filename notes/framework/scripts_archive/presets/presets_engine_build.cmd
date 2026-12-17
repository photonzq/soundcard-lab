@echo off
rem Builds the engine of the repository given as the first argument, release, in a build folder of its own,
rem %LOCALAPPDATA%\soundcard-engine-build\presets-engine, for the presets' live check (framework_plan.md, Section
rem 86.17), so that the shared builds and any program running from them are left alone. Configured as build.ps1
rem configures the release engine: the static FFTW of the dependencies' folder (SOUNDCARD_DEPS, else
rem %USERPROFILE%\soundcard-deps\install) and the static C runtime. Only the engine program is built; the live check
rem finds it through SCM_ENGINE_BIN.
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
set E=%LOCALAPPDATA%\soundcard-engine-build\presets-engine
set D=%SOUNDCARD_DEPS%
if "%D%"=="" set D=%USERPROFILE%\soundcard-deps\install
if not exist "%D%\fftw" (echo no static FFTW in %D%\fftw: run packaging\build_deps_windows.cmd once & exit /b 1)
if not exist "%E%\build.ninja" cmake -S "%~1\engine" -B "%E%" -G Ninja -DCMAKE_BUILD_TYPE=Release ^
    -DENGINE_FFTW=ON "-DFFTW3_ROOT=%D%\fftw" -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded 2>&1 || exit /b 1
cmake --build "%E%" --target engine 2>&1 || exit /b 1
echo built
exit /b 0
