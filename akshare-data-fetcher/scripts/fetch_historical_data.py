#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
获取股票历史K线数据
使用 akshare.stock_zh_a_hist()
"""

import sys
import akshare as ak
import pandas as pd
from datetime import datetime, timedelta


def fetch_historical_data(
    stock_code: str,
    period: str = "daily",
    start_date: str = None,
    end_date: str = None,
    adjust: str = "qfq"
) -> dict:
    """
    获取股票历史K线数据

    Args:
        stock_code: 股票代码，如 "300227"
        period: 数据周期，可选 daily/weekly/monthly
        start_date: 开始日期，格式 YYYYMMDD
        end_date: 结束日期，格式 YYYYMMDD
        adjust: 复权类型，可选 qfq(前复权)/hfq(后复权)/空(不复权)

    Returns:
        dict: 历史K线数据
    """
    # 参数验证
    if not stock_code:
        return {"error": "股票代码不能为空"}

    stock_code = stock_code.strip()
    if stock_code.startswith(("sh", "sz", "SH", "SZ")):
        stock_code = stock_code[2:]

    valid_periods = ["daily", "weekly", "monthly"]
    if period not in valid_periods:
        return {"error": f"无效的周期: {period}，可选: {', '.join(valid_periods)}"}

    valid_adjust = ["qfq", "hfq", ""]
    if adjust not in valid_adjust:
        return {"error": f"无效的复权类型: {adjust}，可选: qfq(前复权)/hfq(后复权)/空(不复权)"}

    # 默认日期
    if not end_date:
        end_date = datetime.now().strftime("%Y%m%d")
    if not start_date:
        start_date = (datetime.now() - timedelta(days=90)).strftime("%Y%m%d")

    # 验证日期格式
    try:
        datetime.strptime(start_date, "%Y%m%d")
        datetime.strptime(end_date, "%Y%m%d")
    except ValueError:
        return {"error": "日期格式错误，应为 YYYYMMDD，如 20240101"}

    try:
        # 获取历史数据
        df = ak.stock_zh_a_hist(
            symbol=stock_code,
            period=period,
            start_date=start_date,
            end_date=end_date,
            adjust=adjust
        )

        if df is None or df.empty:
            return {"error": f"未找到股票 {stock_code} 在 {start_date} 至 {end_date} 的历史数据"}

        result = {
            "stock_code": stock_code,
            "period": period,
            "adjust": adjust if adjust else "不复权",
            "start_date": start_date,
            "end_date": end_date,
            "fetch_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_records": len(df)
        }

        # 计算统计数据
        stats = {
            "最高价": round(float(df["最高"].max()), 2),
            "最低价": round(float(df["最低"].min()), 2),
            "平均收盘价": round(float(df["收盘"].mean()), 2),
            "总成交量": int(df["成交量"].sum()),
            "总成交额": round(float(df["成交额"].sum()), 2),
            "最大单日涨幅": round(float(df["涨跌幅"].max()), 2),
            "最大单日跌幅": round(float(df["涨跌幅"].min()), 2),
            "平均涨跌幅": round(float(df["涨跌幅"].mean()), 2)
        }
        result["statistics"] = stats

        # 最新数据
        latest = df.iloc[-1]
        result["latest"] = {
            "日期": str(latest["日期"]),
            "开盘": round(float(latest["开盘"]), 2),
            "收盘": round(float(latest["收盘"]), 2),
            "最高": round(float(latest["最高"]), 2),
            "最低": round(float(latest["最低"]), 2),
            "成交量": int(latest["成交量"]),
            "成交额": round(float(latest["成交额"]), 2),
            "涨跌幅": round(float(latest["涨跌幅"]), 2),
            "涨跌额": round(float(latest["涨跌额"]), 2),
            "换手率": round(float(latest["换手率"]), 2)
        }

        # 最近N条数据
        recent_data = []
        for _, row in df.tail(10).iterrows():
            record = {
                "日期": str(row["日期"]),
                "开盘": round(float(row["开盘"]), 2),
                "收盘": round(float(row["收盘"]), 2),
                "最高": round(float(row["最高"]), 2),
                "最低": round(float(row["最低"]), 2),
                "涨跌幅": round(float(row["涨跌幅"]), 2),
                "成交量": int(row["成交量"])
            }
            recent_data.append(record)
        result["recent_data"] = recent_data

        return result

    except Exception as e:
        return {"error": f"获取历史数据失败: {str(e)}"}


def format_output(data: dict) -> str:
    """格式化输出"""
    if "error" in data:
        return f"错误: {data['error']}"

    lines = []
    lines.append(f"股票代码: {data['stock_code']}")
    lines.append(f"数据周期: {data['period']}")
    lines.append(f"复权类型: {data['adjust']}")
    lines.append(f"时间范围: {data['start_date']} 至 {data['end_date']}")
    lines.append(f"数据条数: {data['total_records']}")
    lines.append(f"获取时间: {data['fetch_time']}")
    lines.append("=" * 60)

    lines.append("\n[统计数据]")
    for key, value in data["statistics"].items():
        if isinstance(value, int):
            lines.append(f"  {key}: {value:,}")
        else:
            lines.append(f"  {key}: {value:,.2f}")

    lines.append("\n[最新数据]")
    for key, value in data["latest"].items():
        if isinstance(value, (int, float)):
            lines.append(f"  {key}: {value:,}" if isinstance(value, int) else f"  {key}: {value:.2f}")
        else:
            lines.append(f"  {key}: {value}")

    lines.append("\n[最近K线数据]")
    lines.append(f"{'日期':<12} {'开盘':>8} {'收盘':>8} {'最高':>8} {'最低':>8} {'涨跌幅':>8} {'成交量':>10}")
    lines.append("-" * 70)
    for record in data["recent_data"]:
        lines.append(
            f"{record['日期']:<12} "
            f"{record['开盘']:>8.2f} "
            f"{record['收盘']:>8.2f} "
            f"{record['最高']:>8.2f} "
            f"{record['最低']:>8.2f} "
            f"{record['涨跌幅']:>7.2f}% "
            f"{record['成交量']:>10,}"
        )

    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python fetch_historical_data.py <股票代码> [周期] [开始日期] [结束日期] [复权类型]")
        print("示例: python fetch_historical_data.py 300227 daily 20240101 20240301 qfq")
        print()
        print("参数说明:")
        print("  周期: daily(日线)/weekly(周线)/monthly(月线)")
        print("  复权: qfq(前复权)/hfq(后复权)/空(不复权)")
        sys.exit(1)

    stock_code = sys.argv[1]
    period = sys.argv[2] if len(sys.argv) > 2 else "daily"
    start_date = sys.argv[3] if len(sys.argv) > 3 else None
    end_date = sys.argv[4] if len(sys.argv) > 4 else None
    adjust = sys.argv[5] if len(sys.argv) > 5 else "qfq"

    result = fetch_historical_data(stock_code, period, start_date, end_date, adjust)
    print(format_output(result))
