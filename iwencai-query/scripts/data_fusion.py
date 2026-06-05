#!/usr/bin/env python3
"""
data_fusion.py - 问财 + AKShare 数据融合引擎

功能：
  1. 优先使用问财数据（实时性好）
  2. 问财数据不足时自动补充 AKShare 数据
  3. 对比两个数据源的差异
  4. 生成融合后的数据报告

用法：
  python data_fusion.py <stock_code> <data_type> [--page N] [--limit N]

示例：
  python data_fusion.py 300750 market
  python data_fusion.py 600519 finance
  python data_fusion.py 000001 basic
"""

import argparse
import json
import logging
import os
import re
import secrets
import subprocess
import sys
import urllib.request
import urllib.error
from datetime import datetime, timedelta
from pathlib import Path

# ========== 日志配置 ==========
LOG_DIR = Path.home() / ".claude" / "skills" / "iwencai-query" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = LOG_DIR / "data_fusion.log"

logger = logging.getLogger("data_fusion")
logger.setLevel(logging.DEBUG)

# 文件 handler（详细日志）
_fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
_fh.setLevel(logging.DEBUG)
_fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
logger.addHandler(_fh)

# stderr handler（仅 WARNING 以上）
_sh = logging.StreamHandler(sys.stderr)
_sh.setLevel(logging.WARNING)
_sh.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
logger.addHandler(_sh)

# 数据类型 -> (问财 skill-id, 问财查询模板, AKShare 函数)
DATA_TYPE_REGISTRY = {
    "market": {
        "iwencai_skill": "hithink-market-query",
        "iwencai_query": "{name}{code}最新价格 最新涨跌幅 收盘价 开盘价 最高价 最低价 成交量 成交额 换手率 总市值 流通市值",
        "akshare_func": "_fetch_market",
        "description": "行情数据（价格/涨跌/成交量/市值）",
    },
    "finance": {
        "iwencai_skill": "hithink-finance-query",
        "iwencai_query": "{name}{code}营业收入 净利润 毛利率 净利率 每股收益 每股净资产 总资产 净资产收益率",
        "akshare_func": "_fetch_finance",
        "description": "财务数据（营收/利润/ROE）",
    },
    "basic": {
        "iwencai_skill": "hithink-basicinfo-query",
        "iwencai_query": "{name}{code}上市日期 所属行业 所属概念 总股本 流通股本 公司全称",
        "akshare_func": "_fetch_basic",
        "description": "基本信息（行业/股本/上市日期）",
    },
    "shareholder": {
        "iwencai_skill": "hithink-shareholder-query",
        "iwencai_query": "{name}{code}前十大股东 股东户数 机构持股比例",
        "akshare_func": "_fetch_shareholder",
        "description": "股东信息（十大股东/户数）",
    },
    "valuation": {
        "iwencai_skill": "hithink-market-query",
        "iwencai_query": "{name}{code}市盈率 市净率 市销率 股息率 总市值 流通市值",
        "akshare_func": "_fetch_valuation",
        "description": "估值数据（PE/PB/PS/股息率）",
    },
    "dividend": {
        "iwencai_skill": "hithink-finance-query",
        "iwencai_query": "{name}{code}分红送转 每股派息 分红年度",
        "akshare_func": "_fetch_dividend",
        "description": "分红数据",
    },
}


# ========== 问财 API Key 加载 ==========

def _load_iwencai_api_key() -> str:
    """从环境变量或 shell profile 文件加载 IWENCAI_API_KEY"""
    key = os.environ.get("IWENCAI_API_KEY", "").strip()
    if key:
        return key

    # 尝试从常见 profile 文件中提取
    home = Path.home()
    for rc_name in (".bashrc", ".bash_profile", ".profile"):
        rc_path = home / rc_name
        if rc_path.exists():
            try:
                text = rc_path.read_text(encoding="utf-8", errors="ignore")
                # 匹配 export IWENCAI_API_KEY=xxx 或 IWENCAI_API_KEY=xxx
                m = re.search(r'(?:export\s+)?IWENCAI_API_KEY\s*=\s*["\']?([^"\'#\s]+)', text)
                if m:
                    return m.group(1).strip()
            except Exception:
                continue
    return ""


# ========== 问财数据拉取 ==========

def query_iwencai(stock_code: str, data_type: str, page: int = 1, limit: int = 10) -> dict:
    """直接通过 HTTP 调用问财 OpenAPI 查询数据"""
    cfg = DATA_TYPE_REGISTRY.get(data_type)
    if not cfg:
        logger.error(f"未知数据类型: {data_type}")
        return {"success": False, "error": f"未知数据类型: {data_type}"}

    api_key = _load_iwencai_api_key()
    if not api_key:
        logger.error("IWENCAI_API_KEY 未配置")
        return {"success": False, "error": "IWENCAI_API_KEY 未配置，请在 ~/.bashrc 中设置"}

    query = cfg["iwencai_query"].format(name="", code=stock_code)
    skill_id = cfg["iwencai_skill"]

    url = "https://openapi.iwencai.com/v1/query2data"
    payload = json.dumps({
        "query": query,
        "page": str(page),
        "limit": str(limit),
        "is_cache": "1",
        "expand_index": "true",
    }).encode("utf-8")

    trace_id = secrets.token_hex(32)
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "X-Claw-Call-Type": "normal",
        "X-Claw-Skill-Id": skill_id,
        "X-Claw-Skill-Version": "1.0.0",
        "X-Claw-Plugin-Id": "none",
        "X-Claw-Plugin-Version": "none",
        "X-Claw-Trace-Id": trace_id,
    }

    logger.debug(f"问财请求: stock={stock_code} type={data_type} query={query} trace={trace_id}")

    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            datas = result.get("datas", [])
            code_count = result.get("code_count", 0)
            logger.info(f"问财返回成功: stock={stock_code} type={data_type} 条数={len(datas)}")
            return {
                "success": True,
                "skill_id": skill_id,
                "query": query,
                "code_count": code_count,
                "returned_count": len(datas),
                "page": str(page),
                "limit": str(limit),
                "has_more": int(page) * int(limit) < code_count,
                "chunks_info": result.get("chunks_info", {}),
                "datas": datas,
            }
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore") if e.fp else ""
        err_msg = f"问财 HTTP 错误: status={e.code} body={body[:300]}"
        logger.error(f"stock={stock_code} type={data_type} {err_msg}")
        return {"success": False, "status_code": e.code, "error": body[:500]}
    except urllib.error.URLError as e:
        reason = str(e.reason) if hasattr(e, "reason") else str(e)
        err_msg = f"问财网络错误: {reason}"
        logger.error(f"stock={stock_code} type={data_type} {err_msg}")
        if "timeout" in reason.lower() or "timed out" in reason.lower():
            return {"success": False, "error": f"问财请求超时（30s），请检查网络连接"}
        return {"success": False, "error": err_msg}
    except TimeoutError as e:
        logger.error(f"stock={stock_code} type={data_type} 问财请求超时: {e}")
        return {"success": False, "error": f"问财请求超时（30s），请检查网络连接"}
    except json.JSONDecodeError as e:
        logger.error(f"stock={stock_code} type={data_type} 问财返回 JSON 解析失败: {e}")
        return {"success": False, "error": f"问财返回数据格式异常: {e}"}
    except Exception as e:
        logger.exception(f"stock={stock_code} type={data_type} 问财查询未知异常")
        return {"success": False, "error": f"问财查询失败: {type(e).__name__}: {e}"}


# ========== AKShare 数据拉取 ==========

def _import_akshare():
    """延迟导入 akshare"""
    try:
        import akshare as ak
        return ak
    except ImportError:
        return None


def _normalize_code(stock_code: str) -> str:
    """去除可能的后缀（.SZ / .SH / .BJ），返回纯数字代码"""
    return stock_code.split(".")[0].strip()


def _fetch_market(stock_code: str) -> dict:
    """AKShare: 行情数据（新浪财经数据源，比东方财富更稳定）"""
    ak = _import_akshare()
    if not ak:
        logger.error("akshare 未安装")
        return {"success": False, "error": "akshare 未安装"}
    code = _normalize_code(stock_code)
    logger.debug(f"AKShare _fetch_market: code={code}")
    try:
        # 构造新浪财经格式的股票代码：6开头=sh，0/3开头=sz
        if code.startswith("6"):
            symbol = f"sh{code}"
        elif code.startswith(("0", "3")):
            symbol = f"sz{code}"
        else:
            return {"success": False, "error": f"不支持的股票代码前缀: {code}"}

        # 使用新浪财经数据源获取日线数据（比 stock_zh_a_spot_em 更稳定）
        df = ak.stock_zh_a_daily(symbol=symbol, adjust="")
        if df is None or df.empty:
            return {"success": False, "error": f"AKShare 未找到 {code} 的行情数据"}

        # 取最新一行
        rec = df.iloc[-1].to_dict()

        # 计算涨跌幅（收盘价 vs 前一日收盘价）
        change_pct = ""
        if len(df) >= 2:
            prev_close = df.iloc[-2].get("close", None)
            cur_close = rec.get("close", None)
            if prev_close and cur_close and float(prev_close) != 0:
                try:
                    change_pct = round((float(cur_close) - float(prev_close)) / float(prev_close) * 100, 2)
                except (ValueError, TypeError):
                    pass

        return {
            "success": True,
            "source": "akshare",
            "data": {
                "股票代码": code,
                "股票简称": "",
                "最新价": rec.get("close", ""),
                "涨跌幅": change_pct,
                "成交量(手)": rec.get("volume", ""),
                "成交额": rec.get("amount", ""),
                "换手率": rec.get("turnover", ""),
                "总市值": "",
                "流通市值": "",
                "今开": rec.get("open", ""),
                "最高": rec.get("high", ""),
                "最低": rec.get("low", ""),
            },
        }
    except Exception as e:
        logger.exception(f"AKShare 行情查询失败: stock={stock_code}")
        return {"success": False, "error": f"AKShare 行情查询失败: {e}"}


def _fetch_finance(stock_code: str) -> dict:
    """AKShare: 主要财务指标"""
    ak = _import_akshare()
    if not ak:
        logger.error("akshare 未安装")
        return {"success": False, "error": "akshare 未安装"}
    code = _normalize_code(stock_code)
    logger.debug(f"AKShare _fetch_finance: code={code}")
    try:
        df = ak.stock_financial_abstract_ths(symbol=code, indicator="按年度")
        if df is None or df.empty:
            # 回退：尝试 EM 源
            df = ak.stock_financial_analysis_indicator(symbol=code)
        if df is None or df.empty:
            return {"success": False, "error": f"AKShare 未找到 {code} 的财务数据"}

        # 取最新一期
        latest = df.iloc[0].to_dict()
        # 清理 NaN
        cleaned = {k: (None if str(v) == "nan" else v) for k, v in latest.items()}
        return {"success": True, "source": "akshare", "data": cleaned}
    except Exception as e:
        logger.exception(f"AKShare 财务查询失败: stock={stock_code}")
        return {"success": False, "error": f"AKShare 财务查询失败: {e}"}


def _fetch_basic(stock_code: str) -> dict:
    """AKShare: 基本资料"""
    ak = _import_akshare()
    if not ak:
        logger.error("akshare 未安装")
        return {"success": False, "error": "akshare 未安装"}
    code = _normalize_code(stock_code)
    logger.debug(f"AKShare _fetch_basic: code={code}")
    try:
        # 个股信息
        df = ak.stock_individual_info_em(symbol=code)
        if df is None or df.empty:
            return {"success": False, "error": f"AKShare 未找到 {code} 的基本资料"}
        info = dict(zip(df["item"], df["value"]))
        return {"success": True, "source": "akshare", "data": info}
    except Exception as e:
        logger.exception(f"AKShare 基本资料查询失败: stock={stock_code}")
        return {"success": False, "error": f"AKShare 基本资料查询失败: {e}"}


def _fetch_shareholder(stock_code: str) -> dict:
    """AKShare: 十大流通股东"""
    ak = _import_akshare()
    if not ak:
        logger.error("akshare 未安装")
        return {"success": False, "error": "akshare 未安装"}
    code = _normalize_code(stock_code)
    logger.debug(f"AKShare _fetch_shareholder: code={code}")
    try:
        df = ak.stock_gdfx_free_holding_detail_em(symbol=code)
        if df is None or df.empty:
            return {"success": False, "error": f"AKShare 未找到 {code} 的股东数据"}
        records = df.head(10).to_dict(orient="records")
        return {"success": True, "source": "akshare", "data": records}
    except Exception as e:
        logger.exception(f"AKShare 股东查询失败: stock={stock_code}")
        return {"success": False, "error": f"AKShare 股东查询失败: {e}"}


def _fetch_valuation(stock_code: str) -> dict:
    """AKShare: 估值数据（新浪财经数据源，避免东方财富限流）

    注意：新浪财经源不直接提供 PE/PB 等估值指标，
    仅返回基本价格数据，估值指标需从问财等其他源获取。
    """
    ak = _import_akshare()
    if not ak:
        logger.error("akshare 未安装")
        return {"success": False, "error": "akshare 未安装"}
    code = _normalize_code(stock_code)
    logger.debug(f"AKShare _fetch_valuation: code={code}")
    try:
        # 构造新浪财经格式的股票代码：6开头=sh，0/3开头=sz
        if code.startswith("6"):
            symbol = f"sh{code}"
        elif code.startswith(("0", "3")):
            symbol = f"sz{code}"
        else:
            return {"success": False, "error": f"不支持的股票代码前缀: {code}"}

        # 使用新浪财经数据源获取日线数据（比 stock_zh_a_spot_em 更稳定）
        df = ak.stock_zh_a_daily(symbol=symbol, adjust="")
        if df is None or df.empty:
            return {"success": False, "error": f"AKShare 未找到 {code} 的估值相关数据"}

        # 取最新一行
        rec = df.iloc[-1].to_dict()

        # 计算涨跌幅
        change_pct = ""
        if len(df) >= 2:
            prev_close = df.iloc[-2].get("close", None)
            cur_close = rec.get("close", None)
            if prev_close and cur_close and float(prev_close) != 0:
                try:
                    change_pct = round((float(cur_close) - float(prev_close)) / float(prev_close) * 100, 2)
                except (ValueError, TypeError):
                    pass

        return {
            "success": True,
            "source": "akshare_sina",
            "data": {
                "股票代码": code,
                "最新价": rec.get("close", ""),
                "涨跌幅": change_pct,
                "开盘价": rec.get("open", ""),
                "最高价": rec.get("high", ""),
                "最低价": rec.get("low", ""),
                "成交量(手)": rec.get("volume", ""),
                "成交额": rec.get("amount", ""),
                "_note": "新浪财经数据源不提供PE/PB/PS/股息率等估值指标，估值数据需从问财等其他源获取",
            },
        }
    except Exception as e:
        logger.exception(f"AKShare 估值查询失败: stock={stock_code}")
        return {"success": False, "error": f"AKShare 估值查询失败: {e}"}


def _fetch_dividend(stock_code: str) -> dict:
    """AKShare: 分红送转"""
    ak = _import_akshare()
    if not ak:
        logger.error("akshare 未安装")
        return {"success": False, "error": "akshare 未安装"}
    code = _normalize_code(stock_code)
    logger.debug(f"AKShare _fetch_dividend: code={code}")
    try:
        df = ak.stock_history_dividend_detail(symbol=code, indicator="分红")
        if df is None or df.empty:
            return {"success": False, "error": f"AKShare 未找到 {code} 的分红数据"}
        records = df.head(10).to_dict(orient="records")
        return {"success": True, "source": "akshare", "data": records}
    except Exception as e:
        logger.exception(f"AKShare 分红查询失败: stock={stock_code}")
        return {"success": False, "error": f"AKShare 分红查询失败: {e}"}


def query_akshare(stock_code: str, data_type: str) -> dict:
    """根据数据类型调度对应的 AKShare 拉取函数，单个函数失败时记录错误并继续"""
    cfg = DATA_TYPE_REGISTRY.get(data_type)
    if not cfg:
        logger.error(f"AKShare 未知数据类型: {data_type}")
        return {"success": False, "error": f"未知数据类型: {data_type}"}

    func_name = cfg["akshare_func"]
    func = globals().get(func_name)
    if not func:
        logger.error(f"AKShare 未实现的函数: {func_name}")
        return {"success": False, "error": f"未实现的 AKShare 函数: {func_name}"}

    logger.debug(f"AKShare 调用: stock={stock_code} func={func_name}")
    try:
        result = func(stock_code)
        if result.get("success"):
            logger.info(f"AKShare 成功: stock={stock_code} func={func_name}")
        else:
            logger.warning(f"AKShare 失败: stock={stock_code} func={func_name} error={result.get('error', '未知')}")
        return result
    except Exception as e:
        logger.exception(f"AKShare 异常: stock={stock_code} func={func_name}")
        return {"success": False, "error": f"AKShare {func_name} 异常: {type(e).__name__}: {e}"}


# ========== 数据融合 ==========

def fuse_data(iwencai_result: dict, akshare_result: dict, data_type: str) -> dict:
    """
    融合策略：
    1. 问财有数据 -> 以问财为主，AKShare 补充缺失字段
    2. 问财无数据 -> 使用 AKShare 数据
    3. 两者都有 -> 逐字段对比，标记差异
    """
    # 输入校验
    if not isinstance(iwencai_result, dict):
        logger.error(f"fuse_data: iwencai_result 类型异常: {type(iwencai_result)}")
        iwencai_result = {"success": False, "error": f"输入类型异常: {type(iwencai_result).__name__}"}
    if not isinstance(akshare_result, dict):
        logger.error(f"fuse_data: akshare_result 类型异常: {type(akshare_result)}")
        akshare_result = {"success": False, "error": f"输入类型异常: {type(akshare_result).__name__}"}

    iw_ok = bool(iwencai_result.get("success") and iwencai_result.get("datas"))
    ak_ok = bool(akshare_result.get("success") and akshare_result.get("data"))

    fused = {
        "stock_code": "",
        "data_type": data_type,
        "data_type_desc": DATA_TYPE_REGISTRY.get(data_type, {}).get("description", ""),
        "fusion_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "primary_source": "none",
        "iwencai_available": iw_ok,
        "akshare_available": ak_ok,
        "data": {},
        "supplemented_fields": [],
        "conflicts": [],
        "warnings": [],
    }

    # ---- 场景 1: 两者都无数据 ----
    if not iw_ok and not ak_ok:
        iw_err = iwencai_result.get("error", "无数据")
        ak_err = akshare_result.get("error", "无数据")
        logger.warning(f"数据融合失败: 两个数据源均无可用数据。问财错误={iw_err} AKShare错误={ak_err}")
        fused["status"] = "both_failed"
        fused["warnings"].append("两个数据源均无可用数据")
        fused["iwencai_error"] = iw_err
        fused["akshare_error"] = ak_err
        fused["data"] = {}
        fused["error_summary"] = f"问财: {iw_err} | AKShare: {ak_err}"
        return fused

    # ---- 提取标准化数据 ----
    iw_data = {}
    ak_data = {}

    if iw_ok:
        # 问财 datas 是列表，取第一条
        raw = iwencai_result["datas"][0] if iwencai_result["datas"] else {}
        # 键已经是中文，直接使用
        iw_data = {str(k): v for k, v in raw.items() if v is not None and str(v).strip() not in ("", "nan", "None", "--", "-")}
        fused["stock_code"] = iw_data.get("股票代码", "")

    if ak_ok:
        raw = akshare_result["data"]
        if isinstance(raw, dict):
            ak_data = {str(k): v for k, v in raw.items() if v is not None and str(v).strip() not in ("", "nan", "None", "--", "-")}
            if not fused["stock_code"]:
                fused["stock_code"] = ak_data.get("股票代码", "")

    # ---- 场景 2: 仅问财有数据 ----
    if iw_ok and not ak_ok:
        logger.info(f"融合: 仅问财有数据 stock={fused['stock_code']} type={data_type}")
        fused["primary_source"] = "iwencai"
        fused["data"] = iw_data
        fused["warnings"].append("AKShare 数据不可用，仅使用问财数据")
        return fused

    # ---- 场景 3: 仅 AKShare 有数据 ----
    if not iw_ok and ak_ok:
        logger.info(f"融合: 仅 AKShare 有数据 stock={fused['stock_code']} type={data_type}")
        fused["primary_source"] = "akshare"
        fused["data"] = ak_data
        fused["warnings"].append("问财数据不可用，使用 AKShare 补充")
        return fused

    # ---- 场景 4: 两者都有数据 -> 融合 ----
    fused["primary_source"] = "iwencai"
    merged = dict(iw_data)  # 以问财为基准

    # 定义可比较的字段映射（问财字段名 -> AKShare 字段名）
    FIELD_MAP = {
        "market": {
            "最新价": ["最新价"],
            "最新涨跌幅": ["涨跌幅"],
            "成交量(手)": ["成交量(手)"],
            "成交额": ["成交额"],
            "换手率": ["换手率"],
            "总市值": ["总市值"],
            "流通市值": ["流通市值"],
            "开盘价_前复权": ["今开"],
            "最高价_前复权": ["最高"],
            "最低价_前复权": ["最低"],
        },
        "valuation": {
            "市盈率": ["市盈率-动态"],
            "市净率": ["市净率"],
            "总市值": ["总市值"],
            "流通市值": ["流通市值"],
        },
    }

    field_map = FIELD_MAP.get(data_type, {})

    # 补充缺失字段 + 检测冲突
    for ak_key, ak_val in ak_data.items():
        if ak_val is None or str(ak_val).strip() in ("", "nan", "None"):
            continue

        # 查找对应的问财字段
        matched_iw_key = None
        for iw_key, ak_aliases in field_map.items():
            if ak_key in ak_aliases:
                matched_iw_key = iw_key
                break

        if matched_iw_key and matched_iw_key in merged:
            # 问财已有该字段 -> 对比
            iw_val = merged[matched_iw_key]
            try:
                iw_num = float(str(iw_val).replace(",", "").replace("%", ""))
                ak_num = float(str(ak_val).replace(",", "").replace("%", ""))
                diff_pct = abs(iw_num - ak_num) / max(abs(ak_num), 1e-9) * 100
                if diff_pct > 5:  # 差异超过 5% 视为冲突
                    fused["conflicts"].append({
                        "field": matched_iw_key,
                        "iwencai_value": iw_val,
                        "akshare_value": ak_val,
                        "diff_pct": round(diff_pct, 2),
                    })
            except (ValueError, TypeError):
                # 非数值字段，直接比较字符串
                if str(iw_val).strip() != str(ak_val).strip():
                    fused["conflicts"].append({
                        "field": matched_iw_key,
                        "iwencai_value": iw_val,
                        "akshare_value": ak_val,
                    })
        elif matched_iw_key and matched_iw_key not in merged:
            # 问财缺失 -> 补充
            merged[matched_iw_key] = ak_val
            fused["supplemented_fields"].append(matched_iw_key)
        else:
            # 问财没有对应字段 -> 直接补充
            if ak_key not in merged:
                merged[ak_key] = ak_val
                fused["supplemented_fields"].append(ak_key)

    fused["data"] = merged
    return fused


# ========== 报告生成 ==========

def format_report(fused: dict) -> str:
    """生成可读的融合数据报告"""
    lines = []
    lines.append("=" * 60)
    lines.append(f"  数据融合报告 - {fused.get('stock_code', 'N/A')}")
    lines.append(f"  数据类型: {fused.get('data_type_desc', fused.get('data_type', ''))}")
    lines.append(f"  融合时间: {fused.get('fusion_time', '')}")
    lines.append("=" * 60)

    # 数据源状态
    lines.append("")
    lines.append("[数据源状态]")
    lines.append(f"  问财:   {'可用' if fused['iwencai_available'] else '不可用'}")
    lines.append(f"  AKShare: {'可用' if fused['akshare_available'] else '不可用'}")
    lines.append(f"  主数据源: {fused['primary_source']}")

    # 融合数据
    lines.append("")
    lines.append("[融合数据]")
    data = fused.get("data", {})
    if not data:
        lines.append("  (无数据)")
    else:
        # 判断数据格式
        if isinstance(data, list):
            # 列表型（如股东、分红）
            for i, item in enumerate(data[:10]):
                lines.append(f"  --- 第 {i+1} 条 ---")
                if isinstance(item, dict):
                    for k, v in item.items():
                        lines.append(f"    {k}: {v}")
                else:
                    lines.append(f"    {item}")
        else:
            # 字典型
            for k, v in data.items():
                lines.append(f"  {k}: {v}")

    # 补充字段
    if fused.get("supplemented_fields"):
        lines.append("")
        lines.append("[AKShare 补充的字段]")
        for f in fused["supplemented_fields"]:
            lines.append(f"  + {f}")

    # 冲突
    if fused.get("conflicts"):
        lines.append("")
        lines.append("[数据冲突]")
        for c in fused["conflicts"]:
            diff = f" (差异 {c['diff_pct']}%)" if "diff_pct" in c else ""
            lines.append(f"  ! {c['field']}: 问财={c['iwencai_value']} | AKShare={c['akshare_value']}{diff}")

    # 警告
    if fused.get("warnings"):
        lines.append("")
        lines.append("[警告]")
        for w in fused["warnings"]:
            lines.append(f"  - {w}")

    lines.append("")
    lines.append("=" * 60)
    return "\n".join(lines)


# ========== 主程序 ==========

def main():
    parser = argparse.ArgumentParser(
        description="问财 + AKShare 数据融合引擎",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"支持的数据类型:\n" + "\n".join(
            f"  {k:15s} {v['description']}" for k, v in DATA_TYPE_REGISTRY.items()
        ),
    )
    parser.add_argument("stock_code", help="股票代码（如 300750、600519）")
    parser.add_argument("data_type", choices=list(DATA_TYPE_REGISTRY.keys()),
                        help="数据类型")
    parser.add_argument("--page", type=int, default=1, help="问财分页页码 (默认 1)")
    parser.add_argument("--limit", type=int, default=10, help="问财每页条数 (默认 10)")
    parser.add_argument("--json", action="store_true", help="输出原始 JSON 而非报告")
    parser.add_argument("--no-akshare", action="store_true", help="跳过 AKShare，仅用问财")
    parser.add_argument("--verbose", "-v", action="store_true", help="输出详细日志到 stderr")

    args = parser.parse_args()

    # verbose 模式下把 DEBUG 日志也输出到 stderr
    if args.verbose:
        _sh.setLevel(logging.DEBUG)

    logger.info(f"开始数据融合: stock={args.stock_code} type={args.data_type} page={args.page} limit={args.limit}")

    # Step 1: 拉取问财数据
    print(f"[1/3] 查询问财: {args.stock_code} ({args.data_type}) ...", file=sys.stderr)
    iw_result = query_iwencai(args.stock_code, args.data_type, args.page, args.limit)

    # Step 2: 拉取 AKShare 数据
    ak_result = {"success": False, "error": "已跳过"}
    if not args.no_akshare:
        print(f"[2/3] 查询 AKShare: {args.stock_code} ({args.data_type}) ...", file=sys.stderr)
        ak_result = query_akshare(args.stock_code, args.data_type)
    else:
        print("[2/3] 跳过 AKShare (--no-akshare)", file=sys.stderr)

    # Step 3: 融合
    print("[3/3] 融合数据 ...", file=sys.stderr)
    fused = fuse_data(iw_result, ak_result, args.data_type)

    logger.info(f"融合完成: stock={args.stock_code} type={args.data_type} source={fused.get('primary_source')} status={fused.get('status', 'ok')}")

    if args.json:
        # JSON 模式：输出完整的融合结果
        output = {
            "fused": fused,
            "raw_iwencai": iw_result,
            "raw_akshare": ak_result,
        }
        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        # 报告模式
        print(format_report(fused))


if __name__ == "__main__":
    main()
