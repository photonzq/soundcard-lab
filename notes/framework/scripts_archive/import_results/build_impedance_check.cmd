@echo off
rem Builds the gateway and the checks of the ZMA import (impedance, T/S, files) in the release build folder that
rem build.ps1 configured
rem (%LOCALAPPDATA%\soundcard-gateway-build\msvc-release), with Visual Studio 18's C++ tools and CMake; the
rem default target leaves the checks out, so they are named.
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
"C:\Program Files\Microsoft Visual Studio\18\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe" --build "%LOCALAPPDATA%\soundcard-gateway-build\msvc-release" --target gateway impedance_check ts_params_check files_check
