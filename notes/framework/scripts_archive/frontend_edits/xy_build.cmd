@echo off
rem Configures (once) and builds the engine of the repository given as the first argument with Ninja, in
rem %LOCALAPPDATA%\soundcard-engine-build\xy-grade-release, a folder of its own so that the shared build of the
rem presets and any engine running from it are left alone; further arguments go to cmake --build.
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
if not exist "%LOCALAPPDATA%\soundcard-engine-build\xy-grade-release\build.ninja" (
  cmake -S "%~1\engine" -B "%LOCALAPPDATA%\soundcard-engine-build\xy-grade-release" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_EXPORT_COMPILE_COMMANDS=ON 2>&1 || exit /b 1
)
cmake --build "%LOCALAPPDATA%\soundcard-engine-build\xy-grade-release" %2 %3 %4 %5 %6 %7 %8 %9 2>&1
