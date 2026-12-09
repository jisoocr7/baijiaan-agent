@echo off
chcp 65001 >nul
title 百家安 · 米家智能插座 3 直连阿里云测试工具
cd /d "%~dp0"

where python >nul 2>nul
if %errorlevel%==0 (
    python plug_bridge.py
    goto :end
)

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 plug_bridge.py
    goto :end
)

echo [提示] 未检测到 Python，请先安装 Python 3.10+（勾选 Add Python to PATH）。
:end
echo.
pause
