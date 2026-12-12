@echo off
setlocal enabledelayedexpansion
set "EXE="
set "UNROOT=HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall"
for /f "tokens=2,*" %%A in ('reg query "%UNROOT%\*" /s /v DisplayIcon 2^>nul ^| findstr /i "SecretGator"') do if not defined EXE set "ICON=%%B"
if defined ICON for /f "tokens=1 delims=," %%I in ("!ICON!") do if exist "%%~I" set "EXE=%%~I"
if not defined EXE if exist "%LOCALAPPDATA%\Programs\SecretGator\SecretGator.exe" set "EXE=%LOCALAPPDATA%\Programs\SecretGator\SecretGator.exe"
if not defined EXE if exist "%LOCALAPPDATA%\Programs\DataRedactor\DataRedactor.exe" set "EXE=%LOCALAPPDATA%\Programs\DataRedactor\DataRedactor.exe"
if not defined EXE if exist "E:\git_test\SecretGator\SecretGator.exe" set "EXE=E:\git_test\SecretGator\SecretGator.exe"
if not defined EXE goto missing
if not exist "!EXE!" goto missing
start "" "!EXE!"
exit /b 0
:missing
echo [SecretGator] 没有找到已安装的应用。
echo 请先双击「安装 SecretGator.cmd」，或直接运行安装包。
pause
exit /b 1