@echo off
rem Builds the compiled gateway (with its check programs) of a working copy, release, into a build folder of its own,
rem so that the shared builds are not touched. Arguments: the working copy's root, the build folder.
setlocal
set SRC=%~1
set OUT=%~2
set VCVARS=C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat
if not exist "%VCVARS%" set VCVARS=C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat
call "%VCVARS%" >nul || exit /b 1
cmake -S "%SRC%\gateway" -B "%OUT%" -G Ninja -DCMAKE_BUILD_TYPE=Release >nul || exit /b 1
cmake --build "%OUT%" || exit /b 1
echo built
