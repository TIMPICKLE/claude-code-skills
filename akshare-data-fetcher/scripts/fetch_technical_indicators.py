#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
获取股票技术指标数据
支持 MACD、KDJ、RSI、BOLL 等技术指标
"""

import sys
import akshare as ak
import pandas as pd
from datetime import datetime, timedelta


def calculate_macd(df: pd.DataFrame, fast=12, slow=26, signal=9) -> pd.DataFrame:
    """计算MACD指标"""
    close = df["收盘"]
    ema_fast = close.ewm(span=fast, adjust=False).mean()
    ema_slow = close.ewm(span=slow, adjust=False).mean()
    dif = ema_fast - ema_slow
    dea = dif.ewm(span=signal, adjust=False).mean()
    macd = 2 * (dif - dea)
    return pd.DataFrame({"DIF": dif, "DEA": dea, "MACD": macd})


def calculate_kdj(df: pd.DataFrame, n=9, m1=3, m2=3) -> pd.DataFrame:
    """计算KDJ指标"""
    low_n = df["最低"].rolling(window=n).min()
    high_n = df["最高"].rolling(window=n).max()
    rsv = (df["收盘"] - low_n) / (high_n - low_n) * 100

    k = pd.Series(index=df.index, dtype=float)
    d = pd.Series(index=df.index, dtype=float)

    k.iloc[0] = 50
    d.iloc[0] = 50

    for i in range(1, len(df)):
        k.iloc[i] = (2/3) * k.iloc[i-1] + (1/3) * rsv.iloc[i]
        d.iloc[i] = (2/3) * d.iloc[i-1] + (1/3) * k.iloc[i]

    j = 3 * k - 2 * d
    return pd.DataFrame({"K": k, "D": d, "J": j})


def calculate_rsi(df: pd.DataFrame, periods=[6, 12, 24]) -> pd.DataFrame:
    """计算RSI指标"""
    close = df["收盘"]
    delta = close.diff()

    result = {}
    for period in periods:
        gain = delta.where(delta > 0, 0)
        loss = -delta.where(delta < 0, 0)

        avg_gain = gain.rolling(window=period).mean()
        avg_loss = loss.rolling(window=period).mean()

        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        result[f"RSI_{period}"] = rsi

    return pd.DataFrame(result)


def calculate_boll(df: pd.DataFrame, n=20, k=2) -> pd.DataFrame:
    """计算布林带指标"""
    close = df["收盘"]
    middle = close.rolling(window=n).mean()
    std = close.rolling(window=n).std()
    upper = middle + k * std
    lower = middle - k * std
    return pd.DataFrame({"MIDDLE": middle, "UPPER": upper, "LOWER": lower})


def fetch_technical_indicators(stock_code: str, indicator_type: str = "MACD") -> dict:
    """
    获取股票技术指标

    Args:
        stock_code: 股票代码
        indicator_type: 指标类型 (MACD/KDJ/RSI/BOLL/ALL)

    Returns:
        dict: 技术指标数据
    """
    # 参数验证
    if not stock_code:
        return {"error": "股票代码不能为空"}

    stock_code = stock_code.strip()
    if stock_code.startswith(("sh", "sz", "SH", "SZ")):
        stock_code = stock_code[2:]

    indicator_type = indicator_type.upper()
    valid_indicators = ["MACD", "KDJ", "RSI", "BOLL", "ALL"]
    if indicator_type not in valid_indicators:
        return {"error": f"不支持的指标类型: {indicator_type}，可选: {', '.join(valid_indicators)}"}

    try:
        # 获取历史数据（需要足够的数据计算指标）
        end_date = datetime.now().strftime("%Y%m%d")
        start_date = (datetime.now() - timedelta(days=180)).strftime("%Y%m%d")

        df = ak.stock_zh_a_hist(
            symbol=stock_code,
            period="daily",
            start_date=start_date,
            end_date=end_date,
            adjust="qfq"
        )

        if df is None or df.empty:
            return {"error": f"未找到股票 {stock_code} 的历史数据"}

        result = {
            "stock_code": stock_code,
            "indicator_type": indicator_type,
            "fetch_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "data_points": len(df)
        }

        # 计算指定指标
        indicators = {}

        if indicator_type in ["MACD", "ALL"]:
            macd_df = calculate_macd(df)
            indicators["MACD"] = {
                "DIF": round(float(macd_df["DIF"].iloc[-1]), 4),
                "DEA": round(float(macd_df["DEA"].iloc[-1]), 4),
                "MACD": round(float(macd_df["MACD"].iloc[-1]), 4),
                "trend": "金叉" if macd_df["DIF"].iloc[-1] > macd_df["DEA"].iloc[-1] else "死叉"
            }

        if indicator_type in ["KDJ", "ALL"]:
            kdj_df = calculate_kdj(df)
            indicators["KDJ"] = {
                "K": round(float(kdj_df["K"].iloc[-1]), 2),
                "D": round(float(kdj_df["D"].iloc[-1]), 2),
                "J": round(float(kdj_df["J"].iloc[-1]), 2),
                "signal": "超买" if kdj_df["K"].iloc[-1] > 80 else ("超卖" if kdj_df["K"].iloc[-1] < 20 else "中性")
            }

        if indicator_type in ["RSI", "ALL"]:
            rsi_df = calculate_rsi(df)
            indicators["RSI"] = {
                "RSI_6": round(float(rsi_df["RSI_6"].iloc[-1]), 2),
                "RSI_12": round(float(rsi_df["RSI_12"].iloc[-1]), 2),
                "RSI_24": round(float(rsi_df["RSI_24"].iloc[-1]), 2),
                "signal": "超买" if rsi_df["RSI_6"].iloc[-1] > 70 else ("超卖" if rsi_df["RSI_6"].iloc[-1] < 30 else "中性")
            }

        if indicator_type in ["BOLL", "ALL"]:
            boll_df = calculate_boll(df)
            current_price = float(df["收盘"].iloc[-1])
            indicators["BOLL"] = {
                "UPPER": round(float(boll_df["UPPER"].iloc[-1]), 2),
                "MIDDLE": round(float(boll_df["MIDDLE"].iloc[-1]), 2),
                "LOWER": round(float(boll_df["LOWER"].iloc[-1]), 2),
                "position": "上轨以上" if current_price > boll_df["UPPER"].iloc[-1] else
                           ("下轨以下" if current_price < boll_df["LOWER"].iloc[-1] else "中轨附近")
            }

        result["indicators"] = indicators
        result["current_price"] = round(float(df["收盘"].iloc[-1]), 2)

        return result

    except Exception as e:
        return {"error": f"获取技术指标失败: {str(e)}"}


def format_output(data: dict) -> str:
    """格式化输出"""
    if "error" in data:
        return f"错误: {data['error']}"

    lines = []
    lines.append(f"股票代码: {data['stock_code']}")
    lines.append(f"当前价格: {data['current_price']}")
    lines.append(f"指标类型: {data['indicator_type']}")
    lines.append(f"获取时间: {data['fetch_time']}")
    lines.append(f"数据点数: {data['data_points']}")
    lines.append("=" * 60)

    for name, values in data["indicators"].items():
        lines.append(f"\n[{name} 指标]")
        for key, value in values.items():
            lines.append(f"  {key}: {value}")

    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python fetch_technical_indicators.py <股票代码> [指标类型]")
        print("示例: python fetch_technical_indicators.py 300227 MACD")
        print("指标类型: MACD / KDJ / RSI / BOLL / ALL")
        sys.exit(1)

    stock_code = sys.argv[1]
    indicator_type = sys.argv[2] if len(sys.argv) > 2 else "ALL"

    result = fetch_technical_indicators(stock_code, indicator_type)
    print(format_output(result))
