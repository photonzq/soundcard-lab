@echo off
rem Builds the compiled gateway with its checks of the repository given as the first argument, release, in a build folder
rem of its own, %LOCALAPPDATA%\soundcard-engine-build\presets-gateway, so that the shared builds and any program
rem running from them are left alone (the presets of framework_plan.md, Section 86). A second argument "run" also runs
rem every check program and prints the last line of each.
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
set G=%LOCALAPPDATA%\soundcard-engine-build\presets-gateway
if not exist "%G%\build.ninja" cmake -S "%~1\gateway" -B "%G%" -G Ninja -DCMAKE_BUILD_TYPE=Release 2>&1 || exit /b 1
cmake --build "%G%" 2>&1 || exit /b 1
cmake --build "%G%" --target gateway_checks 2>&1 || exit /b 1
echo built
if /i not "%~2"=="run" exit /b 0
for %%f in ("%G%\*_check.exe") do (
    echo ==== %%~nf
    "%%f" > "%G%\%%~nf.out" 2>&1
    echo exit %errorlevel%
)
exit /b 0
