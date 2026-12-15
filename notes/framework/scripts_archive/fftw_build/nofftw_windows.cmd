@echo off
rem The engine and the gateway without FFTW and zlib-ng (static runtime and static HDF5, as build.ps1 builds them with
rem the dependency folder), into nofftw\ beside this script, for the Windows sizes of plan Section 73.6. The programs
rem with FFTW and zlib-ng are those of build.ps1 in %LOCALAPPDATA%\soundcard-*-build\msvc-release.
set VCVARS=C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat
if not exist "%VCVARS%" set VCVARS=C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat
call "%VCVARS%" >nul || exit /b 1
set R=%~dp0..\..\..\..
set D=%USERPROFILE%\soundcard-deps\install
set B=%~dp0nofftw
cd /d "%R%\engine" || exit /b 1
cmake --preset msvc-release -B "%B%\engine" -DENGINE_FFTW=OFF -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded || exit /b 1
cmake --build "%B%\engine" --target engine || exit /b 1
cd /d "%R%\gateway" || exit /b 1
cmake --preset msvc-release -B "%B%\gateway" -DGATEWAY_FFTW=OFF -DGATEWAY_ZLIBNG=OFF -DGATEWAY_HDF5=ON ^
  -DGATEWAY_HDF5_STATIC=ON -DGATEWAY_ZLIB_STATIC=ON -DHDF5_ROOT=%D%\hdf5 -DZLIB_ROOT=%D%\zlib ^
  -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded || exit /b 1
cmake --build "%B%\gateway" --target gateway recorder || exit /b 1
echo built
