@echo off
rem Configures (once) and builds the compiled gateway of the repository given as the first argument, with its check
rem programs, release, in %LOCALAPPDATA%\soundcard-engine-build\xy-grade-gateway, a folder of its own so that the shared
rem builds are left alone; further arguments go to cmake --build (for example --target gateway_checks).
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
if not exist "%LOCALAPPDATA%\soundcard-engine-build\xy-grade-gateway\build.ninja" (
  cmake -S "%~1\gateway" -B "%LOCALAPPDATA%\soundcard-engine-build\xy-grade-gateway" -G Ninja -DCMAKE_BUILD_TYPE=Release 2>&1 || exit /b 1
)
cmake --build "%LOCALAPPDATA%\soundcard-engine-build\xy-grade-gateway" %2 %3 %4 %5 %6 %7 %8 %9 2>&1
