#!/usr/bin/env bash
#===========================================================================
# 问财 OpenAPI 通用查询包装器 v1.1.0
#
# 解决两个核心问题：
# 1. Windows Git Bash 下 Python 子进程无法继承 IWENCAI_API_KEY 环境变量
# 2. cc connect / 不同终端环境下 python 路径不一致导致 exit code 49
#
# 策略：优先 Python（更好的 JSON 处理），自动回退 curl（Git Bash 标配）
#
# 用法:
#   bash iwencai.sh <skill-id> <version> "<query>" [--page N] [--limit N] [--call-type retry]
#
# 示例:
#   bash iwencai.sh hithink-market-query 1.0.0 "联影医疗688271最新价格"
#   bash iwencai.sh hithink-basicinfo-query 1.0.0 "宁德时代上市日期" --limit 3
#===========================================================================

set -e

# ---- Step 1: 加载 API Key ----
# 在同一个 shell 调用链中 source profile 并 export，
# 确保后续子进程（python / curl）能正确继承该环境变量。
for rc in ~/.bashrc ~/.bash_profile ~/.profile; do
    if [ -f "$rc" ]; then source "$rc" 2>/dev/null || true; fi
done
export IWENCAI_API_KEY

if [ -z "$IWENCAI_API_KEY" ]; then
    echo '{"error":"IWENCAI_API_KEY not set. Configure in ~/.bashrc: export IWENCAI_API_KEY=your-key"}' >&2
    exit 1
fi

# ---- Step 2: 解析参数 ----
SKILL_ID="${1:?Usage: iwencai.sh <skill-id> <version> <query> [--page N] [--limit N] [--call-type retry]}"
SKILL_VERSION="${2:?}"
QUERY="${3:?}"
shift 3 2>/dev/null || true

# 解析 --page / --limit / --call-type（bash 侧解析，传给 Python/curl）
PAGE="1"; LIMIT="10"; CALL_TYPE="normal"
while [ $# -gt 0 ]; do
    case "$1" in
        --page)      PAGE="$2"; shift 2 ;;
        --limit)     LIMIT="$2"; shift 2 ;;
        --call-type) CALL_TYPE="$2"; shift 2 ;;
        *) shift ;;
    esac
done

# ---- Step 3: 自动发现可用的 Python ----
find_python() {
    # 按优先级探测可用的 Python 解释器
    for candidate in \
        "python3" \
        "python" \
        "/c/Users/$USER/AppData/Local/Programs/Python/Python313/python.exe" \
        "/c/Users/$USER/AppData/Local/Programs/Python/Python312/python.exe" \
        "/c/Users/$USER/AppData/Local/Programs/Python/Python311/python.exe" \
        "/c/Users/$USER/AppData/Local/Microsoft/WindowsApps/python3.exe" \
        "/c/Users/$USER/AppData/Local/Microsoft/WindowsApps/python.exe" \
        "/c/Python313/python.exe" \
        "/c/Python312/python.exe" \
        "/c/Python311/python.exe" \
        "$PWD/.venv/Scripts/python.exe" \
        "$PWD/.venv/Scripts/python"; do
        if command -v "$candidate" &>/dev/null || [ -x "$candidate" ]; then
            # 验证它能真正运行
            if echo "print(1)" | "$candidate" 2>/dev/null | grep -q "1"; then
                echo "$candidate"
                return 0
            fi
        fi
    done
    return 1
}

TRACE_ID=$(openssl rand -hex 32 2>/dev/null || cat /dev/urandom 2>/dev/null | tr -dc 'a-f0-9' | head -c64 || true)

# ---- Step 4: 调用 API ----
PYTHON_BIN=$(find_python 2>/dev/null || true)

if [ -n "$PYTHON_BIN" ]; then
    # === Python 路径（优先）：JSON 处理更可靠 ===
    "$PYTHON_BIN" -c "
import json, os, secrets, sys, urllib.request, urllib.error

SKILL_ID = '''${SKILL_ID}'''
SKILL_VERSION = '''${SKILL_VERSION}'''
QUERY = '''${QUERY}'''
API_KEY = os.environ['IWENCAI_API_KEY']
PAGE = '${PAGE}'
LIMIT = '${LIMIT}'
CALL_TYPE = '${CALL_TYPE}'

url = 'https://openapi.iwencai.com/v1/query2data'
payload = json.dumps({
    'query': QUERY,
    'page': PAGE,
    'limit': LIMIT,
    'is_cache': '1',
    'expand_index': 'true',
}).encode('utf-8')

trace_id = secrets.token_hex(32)
headers = {
    'Authorization': f'Bearer {API_KEY}',
    'Content-Type': 'application/json',
    'X-Claw-Call-Type': CALL_TYPE,
    'X-Claw-Skill-Id': SKILL_ID,
    'X-Claw-Skill-Version': SKILL_VERSION,
    'X-Claw-Plugin-Id': 'none',
    'X-Claw-Plugin-Version': 'none',
    'X-Claw-Trace-Id': trace_id,
}

req = urllib.request.Request(url, data=payload, headers=headers, method='POST')
try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        result = json.loads(resp.read().decode('utf-8'))
        datas = result.get('datas', [])
        code_count = result.get('code_count', 0)
        output = {
            'success': True,
            'skill_id': SKILL_ID,
            'query': QUERY,
            'code_count': code_count,
            'returned_count': len(datas),
            'page': PAGE,
            'limit': LIMIT,
            'has_more': int(PAGE) * int(LIMIT) < code_count,
            'chunks_info': result.get('chunks_info', {}),
            'datas': datas,
        }
        print(json.dumps(output, ensure_ascii=True, indent=2))
except urllib.error.HTTPError as e:
    body = e.read().decode('utf-8') if e.fp else ''
    print(json.dumps({'success': False, 'status_code': e.code, 'body': body}, ensure_ascii=True))
    sys.exit(1)
except Exception as e:
    print(json.dumps({'success': False, 'error': str(e)}, ensure_ascii=False))
    sys.exit(1)
"

elif command -v curl &>/dev/null; then
    # === curl 回退路径：Git Bash 标配，无需 Python ===
    # 生成 trace_id
    if [ -z "$TRACE_ID" ]; then
        TRACE_ID=$(head -c 32 /dev/urandom 2>/dev/null | xxd -p 2>/dev/null | tr -d '\n' || echo "0000000000000000000000000000000000000000000000000000000000000000")
    fi

    RESPONSE=$(curl -s -w "\n%{http_code}" -X POST "https://openapi.iwencai.com/v1/query2data" \
        -H "Authorization: Bearer ${IWENCAI_API_KEY}" \
        -H "Content-Type: application/json" \
        -H "X-Claw-Call-Type: ${CALL_TYPE}" \
        -H "X-Claw-Skill-Id: ${SKILL_ID}" \
        -H "X-Claw-Skill-Version: ${SKILL_VERSION}" \
        -H "X-Claw-Plugin-Id: none" \
        -H "X-Claw-Plugin-Version: none" \
        -H "X-Claw-Trace-Id: ${TRACE_ID}" \
        -d "{\"query\":\"${QUERY}\",\"page\":\"${PAGE}\",\"limit\":\"${LIMIT}\",\"is_cache\":\"1\",\"expand_index\":\"true\"}" \
        --connect-timeout 10 --max-time 30 2>&1)

    HTTP_CODE=$(echo "$RESPONSE" | tail -1)
    BODY=$(echo "$RESPONSE" | sed '$d')

    if [ "$HTTP_CODE" = "200" ]; then
        # 用 python 美化 JSON 输出；如果没有 python，直接输出原始 JSON
        if [ -n "$PYTHON_BIN" ]; then
            echo "$BODY" | "$PYTHON_BIN" -c "
import json, sys
raw = sys.stdin.read().strip()
try:
    result = json.loads(raw)
    datas = result.get('datas', [])
    code_count = result.get('code_count', 0)
    output = {
        'success': True,
        'skill_id': '${SKILL_ID}',
        'query': '${QUERY}',
        'code_count': code_count,
        'returned_count': len(datas),
        'page': '${PAGE}',
        'limit': '${LIMIT}',
        'has_more': int('${PAGE}') * int('${LIMIT}') < code_count,
        'chunks_info': result.get('chunks_info', {}),
        'datas': datas,
    }
    print(json.dumps(output, ensure_ascii=True, indent=2))
except Exception:
    print(raw)
"
        else
            # 纯 shell 输出：直接打印原始 JSON（curl 回退 + 无 Python 美化）
            echo "$BODY"
        fi
    else
        echo "{\"success\":false,\"status_code\":${HTTP_CODE},\"body\":$(echo "$BODY" | head -c500)}"
        exit 1
    fi

else
    # === 无可用的 HTTP 客户端 ===
    echo '{"error":"No Python or curl found. Please install Python or use Git Bash (which includes curl)."}' >&2
    exit 2
fi
