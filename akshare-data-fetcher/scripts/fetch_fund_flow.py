#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
获取股票资金流向数据
使用 akshare.stock_individual_fund_flow()
支持东方财富源和新浪财经源，自动切换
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
def fetch_from_eastmoney(stock_code: str, market: str = "") -> pd.DataFrame:
    """
    从东方财富源获取资金流向数据

    Args:
        stock_code: 股票代码
        market: 市场标识

    Returns:
        DataFrame: 资金流向数据
    """
    try:
        df = ak.stock_individual_fund_flow(stock=stock_code, market=market)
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
def fetch_from_sina(stock_code: str) -> pd.DataFrame:
    """
    从新浪财经源获取资金流向数据（备用源）

    Args:
        stock_code: 股票代码

    Returns:
        DataFrame: 资金流向数据
    """
    try:
        # 新浪财经的资金流向接口
        df = ak.stock_individual_fund_flow_rank(indicator="今日")
        if df is not None and not df.empty:
            # 过滤出目标股票
            df_target = df[df["代码"].astype(str).str.contains(stock_code)]
            if not df_target.empty:
                return df_target
        return pd.DataFrame()
    except Exception as e:
        error_msg = str(e)
        if "timeout" in error_msg.lower() or "超时" in error_msg:
            raise TimeoutError(f"新浪财经数据源请求超时: {error_msg}") from e
        elif "connection" in error_msg.lower() or "连接" in error_msg:
            raise ConnectionError(f"新浪财经数据源连接失败: {error_msg}") from e
        else:
            raise


def fetch_fund_flow(stock_code: str) -> dict:
    """
    获取个股资金流向数据

    Args:
        stock_code: 股票代码，如 "300227"

    Returns:
        dict: 包含资金流向数据的字典
    """
    # 参数验证
    if not stock_code:
        return {"error": "股票代码不能为空", "error_type": "参数错误"}

    # 清理股票代码（去除可能的前缀）
    stock_code = stock_code.strip()
    if stock_code.startswith(("sh", "sz", "SH", "SZ")):
        stock_code = stock_code[2:]
    if stock_code.startswith(("0", "3", "6")) and len(stock_code) != 6:
        return {"error": f"股票代码格式错误: {stock_code}，应为6位数字", "error_type": "参数错误"}

    df = None
    data_source = "东方财富"

    # 首先尝试东方财富源
    try:
        print(f"[信息] 尝试从东方财富获取 {stock_code} 的资金流向数据...", file=sys.stderr)
        df = fetch_from_eastmoney(stock_code)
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
            print(f"[信息] 尝试从新浪财经获取 {stock_code} 的资金流向数据...", file=sys.stderr)
            df = fetch_from_sina(stock_code)
            if df is None or df.empty:
                return {
                    "error": f"未找到股票 {stock_code} 的资金流向数据（已尝试东方财富和新浪财经源）",
                    "error_type": "数据不存在",
                    "suggestions": [
                        "请确认股票代码是否正确",
                        "该股票可能已停牌或退市",
                        "请稍后重试，可能是临时数据源问题"
                    ]
                }
        except TimeoutError as e:
            return {
                "error": f"所有数据源均超时，无法获取资金流向数据: {str(e)}",
                "error_type": "网络超时",
                "suggestions": ["请检查网络连接", "稍后重试"]
            }
        except ConnectionError as e:
            return {
                "error": f"所有数据源连接失败，无法获取资金流向数据: {str(e)}",
                "error_type": "连接错误",
                "suggestions": ["请检查网络连接", "确认防火墙设置", "稍后重试"]
            }
        except Exception as e:
            return {
                "error": f"获取资金流向数据时发生未知错误: {str(e)}",
                "error_type": "未知错误",
                "suggestions": ["请稍后重试", "如问题持续，请联系技术支持"]
            }

    # 处理数据
    try:
        result = {
            "stock_code": stock_code,
            "fetch_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "data_source": data_source,
            "data": []
        }

        # 获取最近的数据
        for _, row in df.tail(10).iterrows():
            record = {}
            for col in df.columns:
                val = row[col]
                if pd.isna(val):
                    record[col] = None
                elif isinstance(val, (int, float)):
                    record[col] = round(float(val), 2)
                else:
                    record[col] = str(val)
            result["data"].append(record)

        # 计算汇总统计
        numeric_cols = df.select_dtypes(include=[int, float]).columns
        summary = {}
        for col in numeric_cols:
            if "主力" in col or "散户" in col or "净" in col:
                summary[col] = round(float(df[col].tail(5).mean()), 2)

        result["summary"] = summary
        result["total_records"] = len(df)

        return result

    except Exception as e:
        return {
            "error": f"处理资金流向数据时出错: {str(e)}",
            "error_type": "数据处理错误",
            "suggestions": ["数据格式可能异常，请稍后重试"]
        }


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

    lines = []
    lines.append(f"股票代码: {data['stock_code']}")
    lines.append(f"获取时间: {data['fetch_time']}")
    lines.append(f"数据来源: {data.get('data_source', '未知')}")
    lines.append(f"数据条数: {data['total_records']}")
    lines.append("-" * 60)

    if data.get("summary"):
        lines.append("近5日资金流向均值:")
        for key, value in data["summary"].items():
            lines.append(f"  {key}: {value:,.2f}")
        lines.append("-" * 60)

    lines.append("最近资金流向数据:")
    for i, record in enumerate(data["data"][-5:], 1):
        lines.append(f"\n[记录 {i}]")
        for key, value in record.items():
            if value is not None:
                if isinstance(value, float):
                    lines.append(f"  {key}: {value:,.2f}")
                else:
                    lines.append(f"  {key}: {value}")

    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python fetch_fund_flow.py <股票代码>")
        print("示例: python fetch_fund_flow.py 300227")
        sys.exit(1)

    stock_code = sys.argv[1]
    result = fetch_fund_flow(stock_code)
    print(format_output(result))
