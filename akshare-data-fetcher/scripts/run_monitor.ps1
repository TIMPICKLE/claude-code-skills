# AKShare 数据质量监控 PowerShell 脚本
# 用法: .\run_monitor.ps1 -StockCode 300227 -Interval 30

param(
    [string]$StockCode = "300227",
    [int]$Interval = 30,
    [string[]]$DataTypes = @("realtime", "historical"),
    [string]$Format = "json",
    [switch]$Save,
    [switch]$Help
)

# 显示帮助信息
if ($Help) {
    Write-Host "AKShare 数据质量监控 PowerShell 脚本"
    Write-Host ""
    Write-Host "用法:"
    Write-Host "  .\run_monitor.ps1 -StockCode 300227 -Interval 30"
    Write-Host ""
    Write-Host "参数:"
    Write-Host "  -StockCode    股票代码 (默认: 300227)"
    Write-Host "  -Interval     监控间隔，单位：分钟 (默认: 30)"
    Write-Host "  -DataTypes    数据类型，用逗号分隔 (默认: realtime,historical)"
    Write-Host "  -Format       输出格式: text, json, html (默认: json)"
    Write-Host "  -Save         保存报告到文件"
    Write-Host "  -Help         显示此帮助信息"
    Write-Host ""
    Write-Host "示例:"
    Write-Host "  .\run_monitor.ps1 -StockCode 300227 -Interval 30 -Save"
    Write-Host "  .\run_monitor.ps1 -StockCode 300227,688271 -Interval 60 -DataTypes realtime -Format html"
    exit 0
}

# 获取脚本目录
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ScriptPath = Join-Path $ScriptDir "monitor_data_quality.py"

# 检查Python是否可用
try {
    $pythonVersion = python --version 2>&1
    Write-Host "Python版本: $pythonVersion"
} catch {
    Write-Host "错误: 未找到Python，请确保Python已安装并添加到PATH"
    exit 1
}

# 检查脚本是否存在
if (-not (Test-Path $ScriptPath)) {
    Write-Host "错误: 未找到监控脚本: $ScriptPath"
    exit 1
}

# 构建命令参数
$commandArgs = @($ScriptPath) + $StockCode.Split(",") + @("--types") + $DataTypes + @("--format", $Format)

if ($Save) {
    $commandArgs += "--save"
}

if ($Interval -gt 0) {
    $commandArgs += "--schedule", $Interval
}

# 显示配置信息
Write-Host "========================================"
Write-Host "AKShare 数据质量监控"
Write-Host "========================================"
Write-Host "股票代码: $StockCode"
Write-Host "监控间隔: $Interval 分钟"
Write-Host "数据类型: $($DataTypes -join ', ')"
Write-Host "输出格式: $Format"
Write-Host "保存报告: $Save"
Write-Host "脚本路径: $ScriptPath"
Write-Host "========================================"
Write-Host ""
Write-Host "按 Ctrl+C 停止监控"
Write-Host ""

# 运行监控脚本
try {
    & python $commandArgs
} catch {
    Write-Host "监控脚本执行失败: $_"
    exit 1
}

Write-Host ""
Write-Host "监控已停止"
