#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
资金流向数据融合脚本

功能：从问财(iwencai)和AKShare(新浪财经源)两个数据源获取资金流向数据，
进行融合对比，提供更全面的资金流向分析。

用法：
    python fund_flow_fusion.py <股票代码或名称>

示例：
    python fund_flow_fusion.py 联影医疗
    python fund_flow_fusion.py 688271
"""

import json
import subprocess
import sys
import os
import shutil
from datetime import datetime, timedelta

try:
    import akshare as ak
except ImportError:
    ak = None
    print("[警告] akshare 未安装，将仅使用问财数据源。可通过 pip install akshare 安装。", file=sys.stderr)


# iwencai.sh 包装器路径（转换为 MSYS 路径格式，Git Bash 可识别）
def _to_msys_path(win_path):
    """将 Windows 路径转为 MSYS/Git Bash 可识别的路径，如 C:/foo -> /c/foo"""
    p = win_path.replace("\\", "/")
    if len(p) >= 2 and p[1] == ":":
        p = "/" + p[0].lower() + p[2:]
    return p


IWENCAI_SCRIPT = _to_msys_path(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "iwencai.sh")
)


def _find_git_bash():
    """查找 Git Bash 可执行文件路径，避免被 WSL bash 劫持"""
    candidates = [
        r"C:\Program Files\Git\bin\bash.exe",
        r"C:\Program Files\Git\usr\bin\bash.exe",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    # fallback: shutil.which，但要排除 WSL bash
    found = shutil.which("bash")
    if found and "system32" not in found.lower():
        return found
    return "bash"  # 最后兜底


BASH_EXE = _find_git_bash()


def fetch_iwencai_fund_flow(stock_code: str) -> dict:
    """
    通过 iwencai.sh 获取问财资金流向数据。

    Args:
        stock_code: 股票代码或名称，如 "688271" 或 "联影医疗"

    Returns:
        dict: 包含以下字段的资金流向数据
            - source: 数据来源标识
            - stock_name: 股票名称
            - stock_code: 股票代码
            - main_net_inflow: 主力净流入（万元）
            - super_large_net_inflow: 超大单净流入（万元）
            - large_net_inflow: 大单净流入（万元）
            - medium_net_inflow: 中单净流入（万元）
            - small_net_inflow: 小单净流入（万元）
            - raw_data: 原始返回数据
            - error: 错误信息（如有）
    """
    result = {
        "source": "iwencai",
        "stock_name": "",
        "stock_code": "",
        "main_net_inflow": None,
        "super_large_net_inflow": None,
        "large_net_inflow": None,
        "medium_net_inflow": None,
        "small_net_inflow": None,
        "raw_data": None,
        "error": None,
        "fetch_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    try:
        # 构建查询语句 — 使用 astock-selector 获取资金流向（market-query 不含资金流向字段）
        # 注意：查询措辞会影响返回的字段名和数据完整性
        query = f"{stock_code}资金流向主力超大单大单中单小单净流入"

        # 调用 iwencai.sh
        cmd = [BASH_EXE, IWENCAI_SCRIPT, "hithink-astock-selector", "1.0.0", query]
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30,
            encoding="utf-8",
        )

        if proc.returncode != 0:
            result["error"] = f"iwencai.sh 调用失败: {proc.stderr.strip()}"
            return result

        # 解析返回的 JSON 数据
        raw = proc.stdout.strip()
        if not raw:
            result["error"] = "iwencai 返回空数据"
            return result

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            result["raw_data"] = raw
            result["error"] = "iwencai 返回数据非 JSON 格式"
            return result

        result["raw_data"] = data

        # 问财返回结构: {"datas": [{...}], "success": true, ...}
        # 兼容多种返回格式
        if isinstance(data, list):
            items = data
        elif isinstance(data, dict):
            items = data.get("datas", data.get("items", data.get("data", [])))
            if not isinstance(items, list):
                items = [data]
        else:
            result["error"] = "无法解析 iwencai 返回结构"
            return result

        if not items:
            result["error"] = "iwencai 返回空数据列表"
            return result

        item = items[0] if isinstance(items[0], dict) else {}

        # 提取股票基本信息（尝试带编码的 key，因为 Windows 终端编码可能不同）
        def find_key(d, candidates):
            """在字典中模糊匹配 key（精确匹配 + 包含匹配）"""
            for c in candidates:
                if c in d:
                    return d[c]
            # 模糊匹配：key 包含候选词
            for c in candidates:
                for k, v in d.items():
                    if c in str(k):
                        return v
            return None

        stock_name = find_key(item, ["股票简称", "股票名称", "name"])
        stock_code_val = find_key(item, ["股票代码", "code"])
        result["stock_name"] = str(stock_name) if stock_name else ""
        result["stock_code"] = str(stock_code_val) if stock_code_val else stock_code

        # 提取资金流向数据 — 问财字段名可能带日期后缀如 "[20260604]"
        def get_numeric_fuzzy(d, keywords):
            """模糊匹配字典 key 中包含关键词的字段，返回第一个有效数值"""
            # 先精确匹配
            for kw in keywords:
                if kw in d:
                    try:
                        return float(d[kw])
                    except (ValueError, TypeError):
                        pass
            # 再模糊匹配（key 包含关键词）
            for kw in keywords:
                for k, v in d.items():
                    if kw in str(k):
                        try:
                            return float(v)
                        except (ValueError, TypeError):
                            pass
            return None

        result["main_net_inflow"] = get_numeric_fuzzy(item, [
            "主力净流入", "主力资金净流入", "主力净流入额", "主力资金流向",
        ])
        result["super_large_net_inflow"] = get_numeric_fuzzy(item, [
            "超大单净流入", "超大单净流入额", "超大单资金净流入", "特大单净买入额",
        ])
        result["large_net_inflow"] = get_numeric_fuzzy(item, [
            "大单净流入", "大单净流入额", "大单资金净流入", "dde大单净额",
        ])
        result["medium_net_inflow"] = get_numeric_fuzzy(item, [
            "中单净流入", "中单净流入额", "中单资金净流入", "中单净买入额",
        ])
        result["small_net_inflow"] = get_numeric_fuzzy(item, [
            "小单净流入", "小单净流入额", "小单资金净流入", "小单净买入额",
        ])

        # 如果主力净流入未找到但有超大单+大单，尝试计算
        if result["main_net_inflow"] is None:
            sup = result["super_large_net_inflow"]
            lar = result["large_net_inflow"]
            if sup is not None and lar is not None:
                result["main_net_inflow"] = round(sup + lar, 4)

    except subprocess.TimeoutExpired:
        result["error"] = "iwencai.sh 调用超时(30秒)"
    except FileNotFoundError:
        result["error"] = f"iwencai.sh 脚本未找到: {IWENCAI_SCRIPT}"
    except Exception as e:
        result["error"] = f"iwencai 查询异常: {str(e)}"

    return result


def fetch_akshare_fund_flow(stock_code: str) -> dict:
    """
    通过 AKShare (新浪财经源) 获取个股资金流向数据。

    Args:
        stock_code: 股票代码，如 "688271"

    Returns:
        dict: 资金流向数据，字段与 iwencai 返回格式对齐
    """
    result = {
        "source": "akshare_sina",
        "stock_name": "",
        "stock_code": stock_code,
        "main_net_inflow": None,
        "super_large_net_inflow": None,
        "large_net_inflow": None,
        "medium_net_inflow": None,
        "small_net_inflow": None,
        "raw_data": None,
        "error": None,
        "fetch_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    if ak is None:
        result["error"] = "akshare 未安装"
        return result

    # 清理股票代码：去掉市场前缀，只保留纯数字
    code = stock_code
    for prefix in ["sh", "sz", "SH", "SZ", "bj", "BJ"]:
        code = code.replace(prefix, "")
    code = code.strip()

    # 重试机制：最多尝试 3 次，间隔递增
    last_error = None
    for attempt in range(3):
        try:
            return _fetch_akshare_inner(code, result)
        except Exception as e:
            last_error = e
            if attempt < 2:
                import time
                time.sleep(1 * (attempt + 1))

    result["error"] = f"akshare 查询异常（重试3次后失败）: {str(last_error)}"
    return result


def _fetch_akshare_inner(code: str, result: dict) -> dict:
    """akshare 实际查询逻辑（便于重试）"""
    # 使用 akshare 获取个股资金流向（新浪源）
    # stock_individual_fund_flow: 个股资金流向（按日）
    df = ak.stock_individual_fund_flow(stock=code, market="sh" if code.startswith("6") else "sz")

    if df is None or df.empty:
        result["error"] = "akshare 返回空数据"
        return result

    # 保存原始数据的前5行
    result["raw_data"] = df.head(5).to_dict(orient="records")

    # 取最新一条数据（今日）
    latest = df.iloc[-1]
    latest_dict = latest.to_dict()

    # AKShare 返回的列名可能是中文，尝试多种映射
    def get_val(keys):
        for k in keys:
            if k in latest_dict:
                val = latest_dict[k]
                if val is not None and str(val).strip() not in ("", "-", "--", "nan"):
                    try:
                        return float(val)
                    except (ValueError, TypeError):
                        continue
        return None

    result["stock_code"] = code
    result["stock_name"] = get_val(["股票简称", "名称"]) or ""

    # AKShare 资金流向字段映射（单位通常是万元）
    result["main_net_inflow"] = get_val([
        "主力净流入-净额", "主力净流入", "主力净流入额"
    ])
    result["super_large_net_inflow"] = get_val([
        "超大单净流入-净额", "超大单净流入", "超大单净流入额"
    ])
    result["large_net_inflow"] = get_val([
        "大单净流入-净额", "大单净流入", "大单净流入额"
    ])
    result["medium_net_inflow"] = get_val([
        "中单净流入-净额", "中单净流入", "中单净流入额"
    ])
    result["small_net_inflow"] = get_val([
        "小单净流入-净额", "小单净流入", "小单净流入额"
    ])

    return result


def fusion_fund_flow(iwencai: dict, akshare: dict) -> dict:
    """
    融合两个数据源的资金流向数据。

    融合策略：
    1. 优先使用问财数据（字段更丰富）
    2. 问财缺失的字段用 akshare 补充
    3. 两个源都有数据时，进行对比标注差异
    4. 计算差异百分比

    Args:
        iwencai: 问财数据源返回的 dict
        akshare: AKShare 数据源返回的 dict

    Returns:
        dict: 融合后的数据，包含双源对比信息
    """
    # 判断数据可用性
    iwencai_ok = iwencai.get("error") is None and iwencai.get("main_net_inflow") is not None
    akshare_ok = akshare.get("error") is None and akshare.get("main_net_inflow") is not None

    # 确定股票基本信息
    stock_name = iwencai.get("stock_name") or akshare.get("stock_name") or "未知"
    stock_code = iwencai.get("stock_code") or akshare.get("stock_code") or "未知"

    # 资金流向字段列表
    flow_fields = [
        ("main_net_inflow", "主力净流入"),
        ("super_large_net_inflow", "超大单净流入"),
        ("large_net_inflow", "大单净流入"),
        ("medium_net_inflow", "中单净流入"),
        ("small_net_inflow", "小单净流入"),
    ]

    fused = {
        "stock_name": stock_name,
        "stock_code": stock_code,
        "fusion_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "data_available": {"iwencai": iwencai_ok, "akshare": akshare_ok},
        "fields": {},
        "source_errors": {},
        "consistency": "unknown",  # 一致性评估
    }

    # 收集错误信息
    if iwencai.get("error"):
        fused["source_errors"]["iwencai"] = iwencai["error"]
    if akshare.get("error"):
        fused["source_errors"]["akshare"] = akshare["error"]

    # 融合各字段
    diff_count = 0
    total_compared = 0

    for field_key, field_name in flow_fields:
        iw_val = iwencai.get(field_key)
        ak_val = akshare.get(field_key)

        # 确定融合值：优先问财，其次 akshare
        if iwencai_ok and iw_val is not None:
            fused_val = iw_val
            primary_source = "iwencai"
        elif akshare_ok and ak_val is not None:
            fused_val = ak_val
            primary_source = "akshare"
        else:
            fused_val = None
            primary_source = "none"

        # 计算差异
        diff_abs = None
        diff_pct = None
        if iw_val is not None and ak_val is not None:
            total_compared += 1
            diff_abs = round(iw_val - ak_val, 4)
            # 百分比差异以较大值为基准
            base = max(abs(iw_val), abs(ak_val))
            if base > 0:
                diff_pct = round((diff_abs / base) * 100, 2)
                if abs(diff_pct) > 10:
                    diff_count += 1

        fused["fields"][field_key] = {
            "name": field_name,
            "value": fused_val,
            "unit": "万元",
            "primary_source": primary_source,
            "iwencai_value": iw_val,
            "akshare_value": ak_val,
            "diff_abs": diff_abs,
            "diff_pct": diff_pct,
        }

    # 一致性评估
    if total_compared == 0:
        fused["consistency"] = "无法对比（仅单源数据）"
    elif diff_count == 0:
        fused["consistency"] = "高度一致"
    elif diff_count <= 1:
        fused["consistency"] = "基本一致"
    else:
        fused["consistency"] = f"存在差异（{diff_count}/{total_compared} 项差异超过10%）"

    return fused


def _fmt_val(val, unit="万元"):
    """格式化数值显示"""
    if val is None:
        return "N/A"
    # 判断单位：如果数值很大，可能是元，转为万元/亿元
    abs_val = abs(val)
    if abs_val >= 1e8:
        return f"{val / 1e8:+.2f} 亿元"
    elif abs_val >= 1e4:
        return f"{val / 1e4:+.2f} 万元"
    else:
        return f"{val:+.2f} {unit}"


def _direction(val):
    """根据数值判断资金方向"""
    if val is None:
        return "无数据"
    if val > 0:
        return "流入"
    elif val < 0:
        return "流出"
    else:
        return "持平"


def format_output(fused: dict) -> str:
    """
    格式化融合数据为易读的文本输出。

    Args:
        fused: fusion_fund_flow 返回的融合数据

    Returns:
        str: 格式化的输出文本
    """
    lines = []
    sep = "=" * 60

    lines.append(sep)
    lines.append(f"  资金流向融合分析报告")
    lines.append(sep)
    lines.append(f"  股票：{fused['stock_name']}（{fused['stock_code']}）")
    lines.append(f"  融合时间：{fused['fusion_time']}")
    lines.append(f"  数据源状态：")
    for src, ok in fused["data_available"].items():
        status = "可用" if ok else f"不可用 - {fused['source_errors'].get(src, '未知原因')}"
        lines.append(f"    - {src}: {status}")
    lines.append(f"  数据一致性：{fused['consistency']}")
    lines.append(sep)
    lines.append("")

    # 主力净流入概况
    main_field = fused["fields"].get("main_net_inflow", {})
    main_val = main_field.get("value")
    lines.append(f"  >>> 今日主力资金：{_fmt_val(main_val)}（{_direction(main_val)}）")
    lines.append("")

    # 详细对比表
    lines.append("  资金流向明细（单位：万元）")
    lines.append("-" * 60)
    header = f"  {'项目':<14} {'融合值':>14} {'问财':>12} {'AKShare':>12} {'差异%':>8}"
    lines.append(header)
    lines.append("-" * 60)

    field_order = [
        "main_net_inflow",
        "super_large_net_inflow",
        "large_net_inflow",
        "medium_net_inflow",
        "small_net_inflow",
    ]

    for key in field_order:
        f = fused["fields"].get(key, {})
        name = f.get("name", key)
        val = f.get("value")
        iw = f.get("iwencai_value")
        ak = f.get("akshare_value")
        diff = f.get("diff_pct")

        # 原始值可能是元，统一转为万元显示
        def to_wan(v):
            return v / 1e4 if v is not None else None

        val_w, iw_w, ak_w = to_wan(val), to_wan(iw), to_wan(ak)
        val_str = f"{val_w:+.2f}" if val_w is not None else "N/A"
        iw_str = f"{iw_w:+.2f}" if iw_w is not None else "N/A"
        ak_str = f"{ak_w:+.2f}" if ak_w is not None else "N/A"
        diff_str = f"{diff:+.1f}%" if diff is not None else "-"

        lines.append(f"  {name:<12} {val_str:>14} {iw_str:>12} {ak_str:>12} {diff_str:>8}")

    lines.append("-" * 60)
    lines.append("")

    # 资金结构分析
    lines.append("  资金结构分析")
    lines.append("-" * 60)

    if main_val is not None:
        # 计算大单小单比例
        super_val = fused["fields"].get("super_large_net_inflow", {}).get("value", 0) or 0
        large_val = fused["fields"].get("large_net_inflow", {}).get("value", 0) or 0
        medium_val = fused["fields"].get("medium_net_inflow", {}).get("value", 0) or 0
        small_val = fused["fields"].get("small_net_inflow", {}).get("value", 0) or 0

        total_abs = abs(super_val) + abs(large_val) + abs(medium_val) + abs(small_val)
        if total_abs > 0:
            lines.append(f"  超大单占比: {abs(super_val)/total_abs*100:.1f}%  |  "
                         f"大单占比: {abs(large_val)/total_abs*100:.1f}%")
            lines.append(f"  中单占比: {abs(medium_val)/total_abs*100:.1f}%  |  "
                         f"小单占比: {abs(small_val)/total_abs*100:.1f}%")
            lines.append("")

        # 简要结论
        if main_val > 0:
            lines.append("  结论：主力资金净流入，大资金看多。")
        elif main_val < 0:
            lines.append("  结论：主力资金净流出，大资金离场。")
        else:
            lines.append("  结论：主力资金持平，多空博弈中。")
    else:
        lines.append("  数据不足，无法进行结构分析。")

    lines.append("")
    lines.append(sep)
    lines.append("  注：融合值优先取问财数据，AKShare 作为补充和交叉验证。")
    lines.append("  差异超过10%可能因数据更新时间或计算口径不同。")
    lines.append(sep)

    return "\n".join(lines)


def main():
    """
    命令行入口。

    用法: python fund_flow_fusion.py <股票代码或名称>
    """
    if len(sys.argv) < 2:
        print("用法: python fund_flow_fusion.py <股票代码或名称>")
        print("示例: python fund_flow_fusion.py 联影医疗")
        print("      python fund_flow_fusion.py 688271")
        sys.exit(1)

    stock_input = sys.argv[1]

    # 支持 --json 参数输出原始 JSON
    json_mode = "--json" in sys.argv

    print(f"[*] 正在查询 {stock_input} 的资金流向数据...", file=sys.stderr)
    print(file=sys.stderr)

    # 步骤1：获取问财数据
    print("[1/3] 获取问财数据...", file=sys.stderr)
    iwencai_data = fetch_iwencai_fund_flow(stock_input)
    if iwencai_data.get("error"):
        print(f"  [警告] 问财: {iwencai_data['error']}", file=sys.stderr)
    else:
        print("  [OK] 问财数据获取成功", file=sys.stderr)

    # 步骤2：获取 AKShare 数据
    print("[2/3] 获取 AKShare (新浪源) 数据...", file=sys.stderr)
    akshare_data = fetch_akshare_fund_flow(stock_input)
    if akshare_data.get("error"):
        print(f"  [警告] AKShare: {akshare_data['error']}", file=sys.stderr)
    else:
        print("  [OK] AKShare 数据获取成功", file=sys.stderr)

    # 步骤3：融合数据
    print("[3/3] 融合数据...", file=sys.stderr)
    fused = fusion_fund_flow(iwencai_data, akshare_data)

    # 输出结果
    if json_mode:
        # JSON 模式：输出完整融合数据（含原始数据）
        output = {
            "fused": fused,
            "iwencai_raw": iwencai_data,
            "akshare_raw": akshare_data,
        }
        print(json.dumps(output, ensure_ascii=True, indent=2))
    else:
        # 文本模式：输出格式化报告
        print(format_output(fused))


if __name__ == "__main__":
    main()
