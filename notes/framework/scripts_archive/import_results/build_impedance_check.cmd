@echo off
rem Builds the gateway and its impedance check alone in the release build folder that build.ps1 configured
rem (%LOCALAPPDATA%\soundcard-gateway-build\msvc-release), with Visual Studio 18's C++ tools and CMake.
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
"C:\Program Files\Microsoft Visual Studio\18\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe" --build "%LOCALAPPDATA%\soundcard-gateway-build\msvc-release" --target impedance_check gateway
