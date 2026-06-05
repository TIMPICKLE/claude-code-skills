@echo off
REM AKShare 数据质量监控批处理脚本
REM 用法: run_monitor.bat [股票代码] [间隔分钟]

setlocal enabledelayedexpansion

REM 设置默认值
set DEFAULT_STOCK=300227
set DEFAULT_INTERVAL=30

REM 获取参数
set STOCK=%1
set INTERVAL=%2

REM 使用默认值（如果未提供参数）
if "%STOCK%"=="" set STOCK=%DEFAULT_STOCK%
if "%INTERVAL%"=="" set INTERVAL=%DEFAULT_INTERVAL%

REM 获取脚本目录
set SCRIPT_DIR=%~dp0
set SCRIPT_PATH=%SCRIPT_DIR%monitor_data_quality.py

REM 检查Python是否可用
python --version >nul 2>&1
if errorlevel 1 (
    echo 错误: 未找到Python，请确保Python已安装并添加到PATH
    pause
    exit /b 1
)

REM 检查脚本是否存在
if not exist "%SCRIPT_PATH%" (
    echo 错误: 未找到监控脚本: %SCRIPT_PATH%
    pause
    exit /b 1
)

REM 显示配置信息
echo ========================================
echo AKShare 数据质量监控
echo ========================================
echo 股票代码: %STOCK%
echo 监控间隔: %INTERVAL% 分钟
echo 脚本路径: %SCRIPT_PATH%
echo ========================================
echo.
echo 按 Ctrl+C 停止监控
echo.

REM 运行监控脚本
python "%SCRIPT_PATH%" %STOCK% --schedule %INTERVAL% --save

REM 如果脚本退出，显示消息
echo.
echo 监控已停止
pause
