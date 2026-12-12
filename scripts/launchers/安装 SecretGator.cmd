@echo off
setlocal
set "SETUP=%~dp0SecretGator-Setup-0.1.0.exe"
if exist "%SETUP%" goto install
echo [SecretGator] 安装包不存在：%SETUP%
pause
exit /b 1
:install
echo 正在安装 SecretGator（静默安装，约 10-20 秒）...
"%SETUP%" /S
if errorlevel 1 goto failed
echo 安装完成，正在启动...
start "" "%LOCALAPPDATA%\Programs\SecretGator\SecretGator.exe"
exit /b 0
:failed
echo.
echo 安装失败：可能还有另一个安装进程在运行，请关闭后重试。
pause
exit /b 1