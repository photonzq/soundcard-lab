@echo off
rem Builds the static libraries that the packaged programs link (notes/framework/framework_plan.md, Sections 38.3 and
rem 73), with the static C runtime (/MT) of the package build, into %USERPROFILE%\soundcard-deps\install: zlib and
rem HDF5's C library for the gateway's HDF5 files, FFTW for the engine's and the gateway's transforms, and zlib-ng for
rem the gateway's persistence pictures. Needs Visual Studio's C++ tools, CMake and Ninja, and the four source releases
rem in %USERPROFILE%\soundcard-deps\src:
rem   https://github.com/madler/zlib/releases/download/v1.3.1/zlib-1.3.1.tar.gz
rem     sha256 9a93b2b7dfdac77ceba5a558a580e74667dd6fede4585b91eefb60f03b72df23
rem   https://github.com/HDFGroup/hdf5/releases/download/hdf5_1.14.6/hdf5-1.14.6.tar.gz
rem     sha256 e4defbac30f50d64e1556374aa49e574417c9e72c6b1de7a4ff88c4b1bea6e9b
rem   https://www.fftw.org/fftw-3.3.10.tar.gz
rem     sha256 56c932549852cddcfafdab3820b0200c7742675be92179e59e6215b340e26467
rem   https://github.com/zlib-ng/zlib-ng/archive/refs/tags/2.2.4.tar.gz, saved as zlib-ng-2.2.4.tar.gz
rem     sha256 a73343c3093e5cdc50d9377997c3815b878fd110bf6511c2c7759f2afb90f5a3
rem Only HDF5's C library is built (no high-level, C++, Fortran, tools, tests or examples), with zlib's deflate filter;
rem FFTW in double precision only, with its SSE2 and AVX2 code (chosen at run time), without threads; zlib-ng with its
rem own interface (zng_ functions), so that it stays apart from zlib.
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
if not exist fftw-3.3.10 tar -xzf fftw-3.3.10.tar.gz || exit /b 1
if not exist zlib-ng-2.2.4 tar -xzf zlib-ng-2.2.4.tar.gz || exit /b 1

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

rem FFTW's CMakeLists.txt calls 3.3.10 3.3.9, the version its fftw_version string and its wisdom carry: corrected first.
rem It also asks for CMake 3.0, which CMake 4 refuses unless told the policies of 3.5 will do (CMAKE_POLICY_VERSION_MINIMUM;
rem older CMake ignores it).
cmake -DFILE="%SRC%\fftw-3.3.10\CMakeLists.txt" -P "%~dp0fftw_version.cmake" || exit /b 1
cmake -S fftw-3.3.10 -B "%DEPS%\build\fftw" -G Ninja %RT% -DCMAKE_INSTALL_PREFIX="%OUT%\fftw" ^
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 ^
  -DBUILD_SHARED_LIBS=OFF -DBUILD_TESTS=OFF -DENABLE_FLOAT=OFF -DENABLE_THREADS=OFF -DENABLE_OPENMP=OFF ^
  -DENABLE_SSE2=ON -DENABLE_AVX2=ON || exit /b 1
cmake --build "%DEPS%\build\fftw" --target install || exit /b 1

cmake -S zlib-ng-2.2.4 -B "%DEPS%\build\zlib-ng" -G Ninja %RT% -DCMAKE_INSTALL_PREFIX="%OUT%\zlib-ng" ^
  -DBUILD_SHARED_LIBS=OFF -DZLIB_COMPAT=OFF -DZLIB_ENABLE_TESTS=OFF -DZLIBNG_ENABLE_TESTS=OFF -DWITH_GTEST=OFF ^
  || exit /b 1
cmake --build "%DEPS%\build\zlib-ng" --target install || exit /b 1
echo static zlib, HDF5, FFTW and zlib-ng installed in %OUT%
