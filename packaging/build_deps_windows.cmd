@echo off
rem Builds the static zlib and HDF5 C libraries that the packaged gateway links (notes/framework/framework_plan.md,
rem Section 38.3), with the static C runtime (/MT) of the package build, into %USERPROFILE%\soundcard-deps\install.
rem Needs Visual Studio's C++ tools, CMake and Ninja, and the two source releases in %USERPROFILE%\soundcard-deps\src:
rem   https://github.com/madler/zlib/releases/download/v1.3.1/zlib-1.3.1.tar.gz
rem     sha256 9a93b2b7dfdac77ceba5a558a580e74667dd6fede4585b91eefb60f03b72df23
rem   https://github.com/HDFGroup/hdf5/releases/download/hdf5_1.14.6/hdf5-1.14.6.tar.gz
rem     sha256 e4defbac30f50d64e1556374aa49e574417c9e72c6b1de7a4ff88c4b1bea6e9b
rem Only HDF5's C library is built (no high-level, C++, Fortran, tools, tests or examples), with zlib's deflate filter.
setlocal
set VCVARS=C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat
if not exist "%VCVARS%" set VCVARS=C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat
call "%VCVARS%" >nul || exit /b 1
set DEPS=%USERPROFILE%\soundcard-deps
set SRC=%DEPS%\src
set OUT=%DEPS%\install
set RT=-DCMAKE_POLICY_DEFAULT_CMP0091=NEW -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded -DCMAKE_BUILD_TYPE=Release
rem No path of this computer in the libraries, which end up inside the gateway: HDF5's error messages name their source
rem files (__FILE__), trimmed here to paths relative to the sources and the build folders; its embedded build
rem information (install and build folders, flags) is left out below (HDF5_ENABLE_EMBEDDED_LIBINFO=OFF).
set CFLAGS=/d1trimfile:%DEPS%\src\ /d1trimfile:%DEPS%\build\
rem Fresh build folders, so that the flags apply to every file
if exist "%DEPS%\build" rmdir /s /q "%DEPS%\build"

cd /d "%SRC%" || exit /b 1
if not exist zlib-1.3.1 tar -xzf zlib-1.3.1.tar.gz || exit /b 1
if not exist hdf5-1.14.6 tar -xzf hdf5-1.14.6.tar.gz || exit /b 1

cmake -S zlib-1.3.1 -B "%DEPS%\build\zlib" -G Ninja %RT% -DCMAKE_INSTALL_PREFIX="%OUT%\zlib" || exit /b 1
cmake --build "%DEPS%\build\zlib" --target install || exit /b 1
rem zlib installs a shared and a static library; HDF5 and the gateway take the static one (zlibstatic.lib)
del /q "%OUT%\zlib\lib\zlib.lib" "%OUT%\zlib\bin\zlib.dll" 2>nul

cmake -S hdf5-1.14.6 -B "%DEPS%\build\hdf5" -G Ninja %RT% -DCMAKE_INSTALL_PREFIX="%OUT%\hdf5" ^
  -DBUILD_SHARED_LIBS=OFF -DBUILD_STATIC_LIBS=ON -DBUILD_STATIC_CRT_LIBS=ON -DBUILD_TESTING=OFF ^
  -DHDF5_ENABLE_EMBEDDED_LIBINFO=OFF ^
  -DHDF5_BUILD_TOOLS=OFF -DHDF5_BUILD_EXAMPLES=OFF -DHDF5_BUILD_HL_LIB=OFF -DHDF5_BUILD_CPP_LIB=OFF ^
  -DHDF5_BUILD_FORTRAN=OFF -DHDF5_BUILD_JAVA=OFF -DHDF5_ENABLE_SZIP_SUPPORT=OFF ^
  -DHDF5_ENABLE_Z_LIB_SUPPORT=ON -DZLIB_USE_EXTERNAL=OFF -DZLIB_ROOT="%OUT%\zlib" ^
  -DZLIB_LIBRARY="%OUT%\zlib\lib\zlibstatic.lib" -DZLIB_INCLUDE_DIR="%OUT%\zlib\include" || exit /b 1
rem HDF5 compiles its build settings (folders, flags, host) into the library: those of this computer are removed
cmake -DFILE="%DEPS%\build\hdf5\src\H5build_settings.c" -DPREFIXES="%DEPS%" -P "%~dp0scrub_build_settings.cmake" || exit /b 1
cmake --build "%DEPS%\build\hdf5" --target install || exit /b 1
echo static zlib and HDF5 installed in %OUT%
