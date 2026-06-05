---
name: iwencai-query
description: 同花顺问财 OpenAPI 通用查询工具。支持行情、财务、基本资料、基金筛选、板块筛选等全品类金融数据查询。必须在 shell 中 source profile 加载 IWENCAI_API_KEY 后调用。
---

# 问财 OpenAPI 通用查询

> **硬性规则：这是所有 hithink-* 问财查询的唯一入口。必须使用 `iwencai.sh` 包装器调用，绝对禁止直接调用 `cli.py`、内联 Python、或其他任何方式。违反此规则会导致 `IWENCAI_API_KEY not set` 错误。**

## 版本

`1.1.1`

### v1.1.0 更新

- **Python 自动发现**：不再硬编码 `python`，依次探测 `python3` → `python` → `Python313/312/311` → `.venv/Scripts/python` 等常见路径，解决 `cc connect` 等环境下 `exit code 49` 的问题
- **curl 回退**：当完全找不到 Python 时，自动使用 `curl`（Git Bash 标配）调用 API，确保在所有终端环境下都能正常工作
- **更好的错误信息**：当 Python 和 curl 都不可用时，给出明确的安装建议

## 核心问题与解决方案

### 问题

在 **Windows + Git Bash** 环境下，用户在 `~/.bashrc` 或 `~/.bash_profile` 中配置了 `IWENCAI_API_KEY`，但 Python 子进程**无法继承**该环境变量，导致所有 `cli.py` 脚本报错 "API 密钥未设置"。

**根因**：Git Bash 的非交互式 shell 不会自动 source profile 文件，`python` 作为子进程启动时 `IWENCAI_API_KEY` 为空。

### 解决方案

**必须在同一个 bash 调用链中**依次执行：
1. `source ~/.bashrc` / `source ~/.bash_profile` — 加载 profile
2. `export IWENCAI_API_KEY` — 显式导出确保子进程可见
3. `python -c "..."` — 用 Python 标准库直接调用 API

**关键**：三步必须在同一个命令中用 `;` 或 `&&` 串联，不可分开执行。

## 使用方式

### 方式一：通用包装器（推荐）

```bash
bash ~/.claude/skills/iwencai-query/scripts/iwencai.sh \
  <skill-id> <skill-version> "<查询语句>" \
  [--page N] [--limit N] [--call-type retry]
```

**示例：**

```bash
# 行情查询
bash ~/.claude/skills/iwencai-query/scripts/iwencai.sh \
  hithink-market-query 1.0.0 "联影医疗688271最新价格涨跌幅成交量"

# 财务数据查询
bash ~/.claude/skills/iwencai-query/scripts/iwencai.sh \
  hithink-finance-query 1.0.0 "贵州茅台2025年ROE净利润营收"

# 基本资料查询
bash ~/.claude/skills/iwencai-query/scripts/iwencai.sh \
  hithink-basicinfo-query 1.0.0 "宁德时代上市日期所属行业"

# 基金筛选
bash ~/.claude/skills/iwencai-query/scripts/iwencai.sh \
  hithink-fund-selector 1.0.0 "近一年收益超过20%的偏股混合型基金"

# 板块筛选
bash ~/.claude/skills/iwencai-query/scripts/iwencai.sh \
  hithink-sector-selector 1.0.0 "资金净流入最大的行业板块"
```

### 方式二：内联 Python（当包装器不可用时）

```bash
source ~/.bashrc 2>/dev/null; source ~/.bash_profile 2>/dev/null; \
export IWENCAI_API_KEY; \
python -c "
import json, os, secrets, urllib.request

api_key = os.environ['IWENCAI_API_KEY']
url = 'https://openapi.iwencai.com/v1/query2data'
payload = json.dumps({
    'query': '你的查询语句',
    'page': '1',
    'limit': '10',
    'is_cache': '1',
    'expand_index': 'true',
}).encode('utf-8')

headers = {
    'Authorization': f'Bearer {api_key}',
    'Content-Type': 'application/json',
    'X-Claw-Call-Type': 'normal',
    'X-Claw-Skill-Id': 'hithink-market-query',
    'X-Claw-Skill-Version': '1.0.0',
    'X-Claw-Plugin-Id': 'none',
    'X-Claw-Plugin-Version': 'none',
    'X-Claw-Trace-Id': secrets.token_hex(32),
}

req = urllib.request.Request(url, data=payload, headers=headers, method='POST')
with urllib.request.urlopen(req, timeout=30) as resp:
    result = json.loads(resp.read().decode('utf-8'))
    print(json.dumps(result, ensure_ascii=False, indent=2))
"
```

## 技能 ID 与版本

所有技能版本均为 `1.0.0`。

### 数据查询类

| 技能 ID | 用途 |
|---------|------|
| `hithink-market-query` | 行情数据（股价、涨跌幅、成交量、资金流向、技术指标） |
| `hithink-finance-query` | 财务数据（ROE、净利润、营收、负债率、现金流） |
| `hithink-basicinfo-query` | 基本资料（上市日期、行业、机构资料、费率） |
| `hithink-macro-query` | 宏观经济（GDP、CPI、PPI、利率、汇率、社融、M2、PMI） |
| `hithink-index-query` | 全球指数（上证、沪深300、纳斯达克、标普500等） |
| `hithink-shareholder-query` | 股东股本（前十大股东、实控人、股权质押、股东人数） |
| `hithink-business-query` | 经营数据（主营构成、客户、供应商、重大合同） |
| `hithink-event-query` | 事件数据（业绩预告、解禁、增发、机构调研、监管函） |
| `hithink-institution-query` | 机构研究（评级、业绩预测、目标价、券商金股） |
| `hithink-futures-query` | 期货期权（行情、波动率、持仓、会员榜单） |

### 搜索类

| 技能 ID | 用途 |
|---------|------|
| `hithink-report-search` | 研报搜索（投研机构研究报告检索） |
| `hithink-announcement-search` | 公告搜索（年报季报、重大合同、资产重组、分红送转） |

### 筛选类

| 技能 ID | 用途 |
|---------|------|
| `hithink-astock-selector` | A股选股（行情/技术/财务/行业多条件组合筛选） |
| `hithink-fund-selector` | 基金筛选（按业绩、风险、持仓、经理等维度） |
| `hithink-sector-selector` | 板块筛选（按估值、资金流向、涨跌幅等条件） |

### 分析类

| 技能 ID | 用途 |
|---------|------|
| `hithink-chain-analysis` | 产业链解读（上下游图谱、行业结构、标的映射） |

## API 端点

- **URL**: `https://openapi.iwencai.com/v1/query2data`
- **Method**: `POST`
- **Content-Type**: `application/json`
- **Timeout**: 30s

## 请求头

| Header | 值 | 说明 |
|--------|-----|------|
| `Authorization` | `Bearer <IWENCAI_API_KEY>` | 仅从环境变量读取 |
| `Content-Type` | `application/json` | |
| `X-Claw-Call-Type` | `normal` / `retry` | retry 用于放宽条件重试 |
| `X-Claw-Skill-Id` | 见上方技能列表 | |
| `X-Claw-Skill-Version` | `1.0.0` | |
| `X-Claw-Plugin-Id` | `none` | |
| `X-Claw-Plugin-Version` | `none` | |
| `X-Claw-Trace-Id` | `secrets.token_hex(32)` | 每次请求 64 字符唯一 ID |

## 请求体

```json
{
  "query": "查询语句",
  "page": "1",
  "limit": "10",
  "is_cache": "1",
  "expand_index": "true"
}
```

## 响应结构

```json
{
  "success": true,
  "skill_id": "hithink-market-query",
  "query": "实际查询语句",
  "code_count": 1,
  "returned_count": 1,
  "page": "1",
  "limit": "10",
  "has_more": false,
  "chunks_info": "...",
  "datas": [
    {
      "股票代码": "688271.SH",
      "股票简称": "联影医疗",
      "最新价": "116.01",
      "涨跌幅": -5.91
    }
  ]
}
```

- `code_count`: 符合条件的总记录数
- `has_more`: 是否还有更多页（`page * limit < code_count`）
- `datas`: 数据数组，字段名均为中文

## 空数据与重试

如果 `datas` 为空，放宽查询条件后重试，**最多 2 次**：

1. **首次重试**：去掉过于苛刻的条件，保留核心查询 — 使用 `--call-type retry`
2. **二次重试**：进一步简化条件或使用更通用的表述

## 常见问题

### exit code 49（`cc connect` 等环境）

**现象**：使用 `cc connect` 调用 Claude Code 查询股票时报 `exit code 49`，提示找不到 `python3`。

**根因**：
1. `cc connect` 的 shell 环境可能与本地不同，PATH 中可能没有 `python` 或 `python3`
2. Windows 上 Python 通常叫 `python.exe` 而非 `python3`
3. 旧版技能文档写的是 `python3 scripts/cli.py`，这在 Windows 上不可用

**解决**：v1.1.0 的 `iwencai.sh` 已自动处理 — 它会依次探测 `python3`、`python`、绝对路径 Python、`.venv` 虚拟环境，找不到 Python 时自动回退到 `curl`（Git Bash 标配，始终可用）。

### API Key 未设置

**现象**：`{"error":"IWENCAI_API_KEY not set..."}` 或提示 "未检测到 IWENCAI_API_KEY 环境变量"

**根因**：没有使用 `iwencai.sh` 包装器，而是直接调用了 `cli.py` 或其他方式。

**解决**：一律改用 `bash ~/.claude/skills/iwencai-query/scripts/iwencai.sh <skill-id> <version> "<查询>"` 。API Key 已配置在 `~/.bash_profile`，包装器会自动加载，无需手动设置。

### 返回空数据

**现象**：`datas` 为空数组

**解决**：
1. 放宽查询条件后重试，使用 `--call-type retry`
2. 最多重试 2 次
3. 如仍无数据，引导用户访问同花顺问财 web 端

## 数据来源

所有数据来源于 **同花顺问财**（https://www.iwencai.com/unifiedwap/chat）。回答用户时必须注明此来源。

## 代码结构

```
iwencai-query/
├── SKILL.md              # 本文件
└── scripts/
    └── iwencai.sh         # 通用查询包装器（bash + 内联 Python）
```
