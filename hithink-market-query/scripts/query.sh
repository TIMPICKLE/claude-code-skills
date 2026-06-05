#!/usr/bin/env bash
#===========================================================================
# 问财 OpenAPI 查询包装脚本
# 解决 Windows Git Bash 下 Python 子进程无法继承环境变量的问题
#===========================================================================
#
# 用法:
#   bash scripts/query.sh "联影医疗688271最新价格涨跌幅"
#   bash scripts/query.sh "上证指数行情" --limit 20
#
# 原理:
#   在同一个 shell 调用链中 source profile → export 环境变量 → 运行 Python，
#   确保 IWENCAI_API_KEY 正确传递给 Python 子进程。
#===========================================================================

set -e

# ---- Step 1: 加载 shell profile 中的环境变量 ----
if [ -f ~/.bashrc ]; then
    source ~/.bashrc 2>/dev/null || true
fi
if [ -f ~/.bash_profile ]; then
    source ~/.bash_profile 2>/dev/null || true
fi
if [ -f ~/.profile ]; then
    source ~/.profile 2>/dev/null || true
fi

# 显式 export 确保子进程可见
export IWENCAI_API_KEY

# ---- Step 2: 校验 API Key ----
if [ -z "$IWENCAI_API_KEY" ]; then
    echo '{"error": "IWENCAI_API_KEY 未设置。请在 ~/.bashrc 或 ~/.bash_profile 中配置。"}'
    exit 1
fi

# ---- Step 3: 转发参数到 Python CLI ----
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
QUERY="$1"
shift 2>/dev/null || true

python "${SCRIPT_DIR}/cli.py" --query "$QUERY" "$@"
