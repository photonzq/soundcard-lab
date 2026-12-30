@echo off
rem Builds the Windows package (notes/framework/framework_plan.md, Section 38) with this one script: the engine, the
rem gateway, the recorder and the launcher with the static runtime and static HDF5, FFTW and zlib-ng, then
rem soundcardlab-<version>-windows-x64.zip in the build folder %USERPROFILE%\soundcard-package-build\windows. Unpacked
rem anywhere, the zip runs by double-clicking soundcardlab.exe.
rem When any of the static libraries is missing from %USERPROFILE%\soundcard-deps\install, it builds them first with
rem packaging\build_deps_windows.cmd, which downloads their source releases and checks their SHA-256 (a network
rem connection is needed then). When the build folder was set up from another copy of the sources, which CMake refuses,
rem it is configured afresh (cmake --fresh). Needs Visual Studio's C++ tools with CMake and Ninja.
rem With --debug-files it also writes soundcardlab-<version>-windows-x64-debug.zip, the programs' PDB files, beside
rem the package (CMake's option SCM_DEBUG_FILES, off by default; BUILDING.md, "A package to redistribute").
rem The pages' scripts are minified in the package by esbuild (CMake's option SCM_MINIFY_JS, on by default), which
rem packaging\minify_web.cmake downloads once into %USERPROFILE%\soundcard-deps\esbuild and checks against its
rem SHA-512 (a network connection is needed then); --no-minify packs them as they are.
setlocal
set "DEBUG_FILES=OFF"
set "MINIFY=ON"
:options
if "%~1"=="" goto options_done
if /i "%~1"=="--debug-files" (set "DEBUG_FILES=ON" & shift & goto options)
if /i "%~1"=="--no-minify" (set "MINIFY=OFF" & shift & goto options)
echo build_package_windows.cmd: unknown option %~1 ^(the options are --debug-files and --no-minify^)
exit /b 1
:options_done
set "ESBUILD_CACHE=%USERPROFILE:\=/%/soundcard-deps/esbuild"
set "OUT=%USERPROFILE%\soundcard-deps\install"
set "MISSING="
for %%f in (zlib\lib\zlibstatic.lib hdf5\lib\libhdf5.lib fftw\lib\fftw3.lib zlib-ng\lib\zlibstatic-ng.lib) do if not exist "%OUT%\%%f" set "MISSING=%%f"
if defined MISSING echo %OUT%\%MISSING% is missing: building the static libraries first
if defined MISSING call "%~dp0build_deps_windows.cmd" || exit /b 1
rem Visual Studio's C++ tools: the newest installation of any edition that has them, as vswhere (installed with every
rem Visual Studio since 2017) names it
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VSDIR="
if exist "%VSWHERE%" for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -prerelease -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSDIR=%%i"
if not defined VSDIR (echo Visual Studio with its C++ tools was not found: install its workload Desktop development with C++ & exit /b 1)
rem vcvars64.bat runs vswhere.exe by name, so its folder goes on PATH first
set "PATH=%PATH%;%ProgramFiles(x86)%\Microsoft Visual Studio\Installer"
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
cd /d "%~dp0.." || exit /b 1
set "BUILD=%USERPROFILE%\soundcard-package-build\windows"
set "CACHED="
if exist "%BUILD%\CMakeCache.txt" for /f "tokens=1,* delims==" %%a in ('findstr /b /c:"CMAKE_HOME_DIRECTORY:INTERNAL=" "%BUILD%\CMakeCache.txt"') do set "CACHED=%%b"
set "HERE=%CD:\=/%"
set "FRESH="
if defined CACHED if /i not "%CACHED%"=="%HERE%" set "FRESH=--fresh"
if defined FRESH echo the build folder was set up from %CACHED%: configuring it afresh from %HERE%
cmake --preset package-windows %FRESH% -DSCM_DEBUG_FILES=%DEBUG_FILES% -DSCM_MINIFY_JS=%MINIFY% "-DSCM_ESBUILD_CACHE=%ESBUILD_CACHE%" || exit /b 1
cmake --build --preset package-windows || exit /b 1
cmake --build --preset package-windows --target package || exit /b 1
if "%DEBUG_FILES%"=="ON" cmake --build --preset package-windows --target debug_files || exit /b 1
