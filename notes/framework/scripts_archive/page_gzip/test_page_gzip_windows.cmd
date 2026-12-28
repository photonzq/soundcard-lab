@echo off
rem Builds the gateway of a source tree twice, each in a build folder of its own, with Visual Studio's C++ tools found
rem as packaging\build_package_windows.cmd finds them: once with zlib-ng (GATEWAY_ZLIBNG, the static zlib-ng in
rem %USERPROFILE%\soundcard-deps\install\zlib-ng, as the packages have it) and once without (a developer's build by
rem default); in each the gateway, page_gzip_check and queue_check, which are then run into <log folder>
rem (framework_plan.md, Section 43.3, item 2).
rem Usage: test_page_gzip_windows.cmd <source tree> <build folder with zlib-ng> <build folder without> <log folder>
setlocal
set "SRC=%~1"
set "ON=%~2"
set "OFF=%~3"
set "LOGS=%~4"
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VSDIR="
if exist "%VSWHERE%" for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -prerelease -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
if not defined VSDIR (echo Visual Studio with its C++ tools was not found & exit /b 1)
set "PATH=%PATH%;%ProgramFiles(x86)%\Microsoft Visual Studio\Installer"
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
if not exist "%LOGS%" mkdir "%LOGS%"
cmake -S "%SRC%\gateway" -B "%ON%" -G Ninja -DCMAKE_BUILD_TYPE=Release -DGATEWAY_ZLIBNG=ON "-Dzlib-ng_ROOT=%USERPROFILE%\soundcard-deps\install\zlib-ng" > "%LOGS%\on-configure.log" 2>&1 || (echo configure with zlib-ng failed & exit /b 1)
cmake --build "%ON%" --target gateway page_gzip_check queue_check > "%LOGS%\on-build.log" 2>&1 || (echo build with zlib-ng failed & exit /b 1)
cmake -S "%SRC%\gateway" -B "%OFF%" -G Ninja -DCMAKE_BUILD_TYPE=Release > "%LOGS%\off-configure.log" 2>&1 || (echo configure without zlib-ng failed & exit /b 1)
cmake --build "%OFF%" --target gateway page_gzip_check queue_check > "%LOGS%\off-build.log" 2>&1 || (echo build without zlib-ng failed & exit /b 1)
cd /d "%LOGS%"
"%ON%\page_gzip_check.exe" > "%LOGS%\on-page_gzip_check.log" 2>&1
echo page_gzip_check with zlib-ng: exit %errorlevel%
"%ON%\queue_check.exe" > "%LOGS%\on-queue_check.log" 2>&1
echo queue_check with zlib-ng: exit %errorlevel%
"%OFF%\page_gzip_check.exe" > "%LOGS%\off-page_gzip_check.log" 2>&1
echo page_gzip_check without zlib-ng: exit %errorlevel%
"%OFF%\queue_check.exe" > "%LOGS%\off-queue_check.log" 2>&1
echo queue_check without zlib-ng: exit %errorlevel%
