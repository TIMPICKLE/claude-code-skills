#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
获取股票实时行情数据
主数据源: akshare.stock_zh_a_spot_em() (东方财富)
备用数据源: akshare.stock_zh_a_spot() (新浪财经)
支持重试机制和自动数据源切换
"""

import sys
import time
import akshare as ak
import pandas as pd
from datetime import datetime
from functools import wraps


def retry_with_exponential_backoff(max_retries=3, base_delay=1.0, max_delay=30.0, exceptions=(Exception,)):
    """
    指数退避重试装饰器

    Args:
        max_retries: 最大重试次数
        base_delay: 基础延迟时间（秒）
        max_delay: 最大延迟时间（秒）
        exceptions: 需要捕获并重试的异常类型

    Returns:
        装饰器函数
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        delay = min(base_delay * (2 ** attempt), max_delay)
                        print(f"[重试] 第 {attempt + 1} 次尝试失败: {str(e)}，{delay:.1f}秒后重试...", file=sys.stderr)
                        time.sleep(delay)
                    else:
                        raise last_exception
        return wrapper
    return decorator


@retry_with_exponential_backoff(max_retries=2, base_delay=1.5, exceptions=(ConnectionError, TimeoutError, Exception))
def fetch_from_eastmoney() -> pd.DataFrame:
    """
    从东方财富源获取全部A股实时行情数据

    Returns:
        DataFrame: 实时行情数据
    """
    try:
        df = ak.stock_zh_a_spot_em()
        return df
    except Exception as e:
        error_msg = str(e)
        if "timeout" in error_msg.lower() or "超时" in error_msg:
            raise TimeoutError(f"东方财富数据源请求超时: {error_msg}") from e
        elif "connection" in error_msg.lower() or "连接" in error_msg:
            raise ConnectionError(f"东方财富数据源连接失败: {error_msg}") from e
        else:
            raise


@retry_with_exponential_backoff(max_retries=2, base_delay=1.5, exceptions=(ConnectionError, TimeoutError, Exception))
def fetch_from_sina() -> pd.DataFrame:
    """
    从新浪财经源获取全部A股实时行情数据（备用源）

    Returns:
        DataFrame: 实时行情数据
    """
    try:
        df = ak.stock_zh_a_spot()
        return df
    except Exception as e:
        error_msg = str(e)
        if "timeout" in error_msg.lower() or "超时" in error_msg:
            raise TimeoutError(f"新浪财经数据源请求超时: {error_msg}") from e
        elif "connection" in error_msg.lower() or "连接" in error_msg:
            raise ConnectionError(f"新浪财经数据源连接失败: {error_msg}") from e
        else:
            raise


def fetch_realtime_quote(stock_code: str) -> dict:
    """
    获取股票实时行情

    Args:
        stock_code: 股票代码，如 "300227"

    Returns:
        dict: 实时行情数据
    """
    # 参数验证
    if not stock_code:
        return {"error": "股票代码不能为空", "error_type": "参数错误"}

    stock_code = stock_code.strip()
    if stock_code.startswith(("sh", "sz", "SH", "SZ")):
        stock_code = stock_code[2:]

    if len(stock_code) != 6 or not stock_code.isdigit():
        return {"error": f"股票代码格式错误: {stock_code}，应为6位数字", "error_type": "参数错误"}

    df = None
    data_source = "东方财富"

    # 首先尝试东方财富源
    try:
        print(f"[信息] 尝试从东方财富获取实时行情数据...", file=sys.stderr)
        df = fetch_from_eastmoney()
    except TimeoutError as e:
        print(f"[警告] 东方财富源超时: {str(e)}", file=sys.stderr)
        data_source = "新浪财经（备用）"
    except ConnectionError as e:
        print(f"[警告] 东方财富源连接失败: {str(e)}", file=sys.stderr)
        data_source = "新浪财经（备用）"
    except Exception as e:
        print(f"[警告] 东方财富源失败: {str(e)}", file=sys.stderr)
        data_source = "新浪财经（备用）"

    # 如果东方财富源失败，尝试新浪财经源
    if df is None or df.empty:
        try:
            print(f"[信息] 尝试从新浪财经获取实时行情数据...", file=sys.stderr)
            df = fetch_from_sina()
            if df is None or df.empty:
                return {
                    "error": f"无法获取实时行情数据（已尝试东方财富和新浪财经源）",
                    "error_type": "数据获取失败",
                    "suggestions": [
                        "请检查网络连接",
                        "当前可能非交易时间，数据可能延迟",
                        "请稍后重试，可能是临时数据源问题"
                    ]
                }
        except TimeoutError as e:
            return {
                "error": f"所有数据源均超时，无法获取实时行情: {str(e)}",
                "error_type": "网络超时",
                "suggestions": ["请检查网络连接", "稍后重试"]
            }
        except ConnectionError as e:
            return {
                "error": f"所有数据源连接失败，无法获取实时行情: {str(e)}",
                "error_type": "连接错误",
                "suggestions": ["请检查网络连接", "确认防火墙设置", "稍后重试"]
            }
        except Exception as e:
            return {
                "error": f"获取实时行情时发生未知错误: {str(e)}",
                "error_type": "未知错误",
                "suggestions": ["请稍后重试", "如问题持续，请联系技术支持"]
            }

    # 查找目标股票
    stock_row = df[df["代码"] == stock_code]

    if stock_row.empty:
        return {
            "error": f"未找到股票 {stock_code} 的行情数据",
            "error_type": "数据不存在",
            "data_source": data_source,
            "suggestions": [
                "请确认股票代码是否正确",
                "该股票可能已停牌或退市",
                "请稍后重试"
            ]
        }

    row = stock_row.iloc[0]

    # 构建结果
    result = {
        "stock_code": stock_code,
        "fetch_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "data_source": data_source,
        "quote": {
            "名称": str(row.get("名称", "")),
            "最新价": round(float(row.get("最新价", 0)), 2) if pd.notna(row.get("最新价")) else None,
            "涨跌幅": round(float(row.get("涨跌幅", 0)), 2) if pd.notna(row.get("涨跌幅")) else None,
            "涨跌额": round(float(row.get("涨跌额", 0)), 2) if pd.notna(row.get("涨跌额")) else None,
            "成交量(手)": int(row.get("成交量", 0)) if pd.notna(row.get("成交量")) else None,
            "成交额": round(float(row.get("成交额", 0)), 2) if pd.notna(row.get("成交额")) else None,
            "振幅": round(float(row.get("振幅", 0)), 2) if pd.notna(row.get("振幅")) else None,
            "最高": round(float(row.get("最高", 0)), 2) if pd.notna(row.get("最高")) else None,
            "最低": round(float(row.get("最低", 0)), 2) if pd.notna(row.get("最低")) else None,
            "今开": round(float(row.get("今开", 0)), 2) if pd.notna(row.get("今开")) else None,
            "昨收": round(float(row.get("昨收", 0)), 2) if pd.notna(row.get("昨收")) else None,
            "换手率": round(float(row.get("换手率", 0)), 2) if pd.notna(row.get("换手率")) else None,
            "市盈率-动态": round(float(row.get("市盈率-动态", 0)), 2) if pd.notna(row.get("市盈率-动态")) else None,
            "市净率": round(float(row.get("市净率", 0)), 2) if pd.notna(row.get("市净率")) else None,
            "总市值": round(float(row.get("总市值", 0)), 2) if pd.notna(row.get("总市值")) else None,
            "流通市值": round(float(row.get("流通市值", 0)), 2) if pd.notna(row.get("流通市值")) else None,
            "60日涨跌幅": round(float(row.get("60日涨跌幅", 0)), 2) if pd.notna(row.get("60日涨跌幅")) else None,
            "年初至今涨跌幅": round(float(row.get("年初至今涨跌幅", 0)), 2) if pd.notna(row.get("年初至今涨跌幅")) else None,
        }
    }

    # 计算涨跌状态
    change_pct = result["quote"]["涨跌幅"]
    if change_pct is not None:
        if change_pct > 0:
            result["quote"]["状态"] = "上涨"
        elif change_pct < 0:
            result["quote"]["状态"] = "下跌"
        else:
            result["quote"]["状态"] = "平盘"

    return result


def format_output(data: dict) -> str:
    """格式化输出"""
    if "error" in data:
        lines = [f"错误: {data['error']}"]
        if "error_type" in data:
            lines.append(f"错误类型: {data['error_type']}")
        if "suggestions" in data:
            lines.append("建议:")
            for suggestion in data["suggestions"]:
                lines.append(f"  - {suggestion}")
        return "\n".join(lines)

    quote = data["quote"]
    lines = []

    lines.append(f"股票代码: {data['stock_code']}")
    lines.append(f"股票名称: {quote['名称']}")
    lines.append(f"获取时间: {data['fetch_time']}")
    lines.append(f"数据来源: {data.get('data_source', '未知')}")
    lines.append("=" * 60)

    lines.append("\n[实时行情]")
    lines.append(f"  最新价: {quote['最新价']}")
    lines.append(f"  涨跌幅: {quote['涨跌幅']}%")
    lines.append(f"  涨跌额: {quote['涨跌额']}")
    lines.append(f"  状态: {quote.get('状态', '未知')}")

    lines.append("\n[价格区间]")
    lines.append(f"  今开: {quote['今开']}")
    lines.append(f"  最高: {quote['最高']}")
    lines.append(f"  最低: {quote['最低']}")
    lines.append(f"  昨收: {quote['昨收']}")
    lines.append(f"  振幅: {quote['振幅']}%")

    lines.append("\n[成交信息]")
    lines.append(f"  成交量: {quote['成交量(手)']:,} 手")
    lines.append(f"  成交额: {quote['成交额']:,.2f} 元")
    lines.append(f"  换手率: {quote['换手率']}%")

    lines.append("\n[估值信息]")
    lines.append(f"  市盈率(动态): {quote['市盈率-动态']}")
    lines.append(f"  市净率: {quote['市净率']}")
    lines.append(f"  总市值: {quote['总市值']:,.2f} 元")
    lines.append(f"  流通市值: {quote['流通市值']:,.2f} 元")

    lines.append("\n[涨跌幅统计]")
    lines.append(f"  60日涨跌幅: {quote['60日涨跌幅']}%")
    lines.append(f"  年初至今涨跌幅: {quote['年初至今涨跌幅']}%")

    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python fetch_realtime_quote.py <股票代码>")
        print("示例: python fetch_realtime_quote.py 300227")
        sys.exit(1)

    stock_code = sys.argv[1]
    result = fetch_realtime_quote(stock_code)
    print(format_output(result))
