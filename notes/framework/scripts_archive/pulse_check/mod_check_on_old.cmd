@echo off
rem Runs the new mod_checks (section 13, edges on frames) against the modulation code as it was before plan Section
rem 126.8's fix: the engine of a commit exported to a scratch folder, its mod_checks.cpp replaced by the working one,
rem only the mod_checks target built, with Visual Studio's C++ tools found as probe_windows.cmd finds them. The check
rem should fail there and pass on the fixed code.
rem Usage: mod_check_on_old.cmd <repository root> <commit> <scratch folder>
setlocal
set "SRC=%~1"
set "REV=%~2"
set "OUT=%~3"
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VSDIR="
if exist "%VSWHERE%" for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -prerelease -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
if not defined VSDIR (echo Visual Studio with its C++ tools was not found & exit /b 1)
set "PATH=%PATH%;%ProgramFiles(x86)%\Microsoft Visual Studio\Installer"
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
if exist "%OUT%" rmdir /s /q "%OUT%"
mkdir "%OUT%\tree"
rem the engine with the gateway's bundled yyjson, which its CMakeLists.txt takes from ..\gateway
git -C "%SRC%" archive --format=zip -o "%OUT%\engine.zip" %REV% engine gateway/third_party/yyjson || exit /b 1
tar -xf "%OUT%\engine.zip" -C "%OUT%\tree" || exit /b 1
copy /y "%SRC%\engine\diagnostics\mod_checks.cpp" "%OUT%\tree\engine\diagnostics\mod_checks.cpp" >nul || exit /b 1
cmake -S "%OUT%\tree\engine" -B "%OUT%\build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DENGINE_FFTW=OFF -DENGINE_MKL=OFF > "%OUT%\configure.log" 2>&1 || (echo configure failed & type "%OUT%\configure.log" & exit /b 1)
cmake --build "%OUT%\build" --target mod_checks > "%OUT%\build.log" 2>&1 || (echo build failed & type "%OUT%\build.log" & exit /b 1)
"%OUT%\build\mod_checks.exe"
