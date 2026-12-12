@echo off
rem Builds the engine (with its check programs dsp_checks and command_checks) and the compiled gateway (with its check
rem programs) of a working copy into a build folder of its own, so that the main checkout's builds are not touched.
rem Arguments: the working copy's root, the build folder.
setlocal
set SRC=%~1
set OUT=%~2
set VCVARS=C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat
if not exist "%VCVARS%" set VCVARS=C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat
call "%VCVARS%" >nul || exit /b 1
cmake -S "%SRC%\engine" -B "%OUT%\engine" -G Ninja -DCMAKE_BUILD_TYPE=Release >nul || exit /b 1
cmake --build "%OUT%\engine" --target engine dsp_checks command_checks || exit /b 1
cmake -S "%SRC%\gateway" -B "%OUT%\gateway" -G Ninja -DCMAKE_BUILD_TYPE=Release >nul || exit /b 1
cmake --build "%OUT%\gateway" || exit /b 1
echo built
