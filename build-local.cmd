@echo off
setlocal
cd /d "%~dp0"
set "CARGO_HOME=%CD%\.build\cargo"
set "RUSTUP_HOME=%CD%\.build\rustup"
set "CARGO_TARGET_DIR=%CD%\.build\target"
set "PATH=%CARGO_HOME%\bin;%PATH%"
call "C:\Program Files\Microsoft Visual Studio\18\Insiders\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64 || exit /b 1
cd /d "%~dp0src-tauri"
cargo build --locked -j 4 > "..\.build\compile.log" 2>&1 || exit /b 1
copy /y "..\.build\target\debug\neuralos.exe" "..\NeuralOS.exe"
