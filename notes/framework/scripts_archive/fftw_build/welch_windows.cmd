@echo off
rem welchbench_fftw.cpp on Windows (plan Section 73.6), into welchwin\ beside this script: pocketfft, FFTW without
rem wisdom (measuring each length), FFTW from the wisdom; MSVC /O2 with the static runtime, FFTW from the dependency
rem folder. One run of each.
set VCVARS=C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat
if not exist "%VCVARS%" set VCVARS=C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat
call "%VCVARS%" >nul || exit /b 1
set E=%~dp0..\..\..\..\engine
set D=%USERPROFILE%\soundcard-deps\install
set W=%~dp0welchwin
if not exist "%W%" mkdir "%W%"
cd /d "%W%" || exit /b 1
cl /nologo /O2 /MT /EHsc /std:c++20 /I"%E%\src" /I"%E%\third_party\pocketfft" "%~dp0welchbench_fftw.cpp" ^
  "%E%\src\spectrum.cpp" "%E%\src\fft.cpp" /Fe:"%W%\wb_pocketfft.exe" > build.log || exit /b 1
cl /nologo /O2 /MT /EHsc /std:c++20 /DSCM_FFTW /I"%E%\src" /I"%E%\third_party\pocketfft" /I"%D%\fftw\include" ^
  "%~dp0welchbench_fftw.cpp" "%E%\src\spectrum.cpp" "%E%\src\fft.cpp" "%D%\fftw\lib\fftw3.lib" ^
  /Fe:"%W%\wb_fftw.exe" >> build.log || exit /b 1
del /q "%W%\wisdom.txt" 2>nul
"%W%\wb_pocketfft.exe" off > welch_pocketfft_win.txt
"%W%\wb_fftw.exe" "%W%\wisdom.txt" > welch_fftw_first_win.txt
"%W%\wb_fftw.exe" "%W%\wisdom.txt" > welch_fftw_measured_win.txt
echo done
