@echo off
rem Builds the compiled gateway with its checks of the repository given as the first argument, release, in a build folder
rem of its own, %LOCALAPPDATA%\soundcard-engine-build\presets-gateway, so that the shared builds and any program
rem running from them are left alone (the presets of framework_plan.md, Section 86). Configured as build.ps1 configures
rem the release gateway: static HDF5 and zlib, static FFTW and zlib-ng from the dependencies' folder (SOUNDCARD_DEPS,
rem else %USERPROFILE%\soundcard-deps\install), and the static C runtime. A second argument "run" also runs every
rem check program, each one's output in its .out file beside it.
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
set G=%LOCALAPPDATA%\soundcard-engine-build\presets-gateway
set D=%SOUNDCARD_DEPS%
if "%D%"=="" set D=%USERPROFILE%\soundcard-deps\install
for %%p in (hdf5 zlib fftw zlib-ng) do if not exist "%D%\%%p" (echo no %%p in %D%: run packaging\build_deps_windows.cmd once & exit /b 1)
if not exist "%G%\build.ninja" cmake -S "%~1\gateway" -B "%G%" -G Ninja -DCMAKE_BUILD_TYPE=Release ^
    -DGATEWAY_HDF5=ON -DGATEWAY_HDF5_STATIC=ON -DGATEWAY_ZLIB_STATIC=ON "-DHDF5_ROOT=%D%\hdf5" "-DZLIB_ROOT=%D%\zlib" ^
    -DGATEWAY_FFTW=ON "-DFFTW3_ROOT=%D%\fftw" -DGATEWAY_ZLIBNG=ON "-Dzlib-ng_ROOT=%D%\zlib-ng" ^
    -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded 2>&1 || exit /b 1
cmake --build "%G%" 2>&1 || exit /b 1
cmake --build "%G%" --target gateway_checks 2>&1 || exit /b 1
echo built
if /i not "%~2"=="run" exit /b 0
for %%f in ("%G%\*_check.exe") do (
    echo ==== %%~nf
    "%%f" > "%G%\%%~nf.out" 2>&1
)
exit /b 0
