#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
验证AKShare数据的准确性和完整性
- 对比问财数据和AKShare数据的差异
- 生成数据质量报告
"""

import sys
import os
import json
import subprocess
import pandas as pd
from datetime import datetime
from typing import Dict, List, Optional, Tuple

# 设置标准输出编码为UTF-8
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fetch_realtime_quote import fetch_realtime_quote
from fetch_historical_data import fetch_historical_data
from fetch_fund_flow import fetch_fund_flow
from fetch_technical_indicators import fetch_technical_indicators


class DataValidator:
    """数据验证器"""

    # 问财脚本路径
    IWENCAI_SCRIPT = os.path.expanduser("~/.claude/skills/iwencai-query/scripts/iwencai.sh")

    # 数据类型定义
    DATA_TYPES = {
        "realtime": "实时行情",
        "historical": "历史K线",
        "fund_flow": "资金流向",
        "technical": "技术指标"
    }

    # 字段映射：AKShare字段 -> 问财字段
    FIELD_MAPPING = {
        "realtime": {
            "最新价": ["最新价", "现价", "收盘价"],
            "涨跌幅": ["涨跌幅", "涨幅"],
            "成交量(手)": ["成交量"],
            "成交额": ["成交额"],
            "市盈率-动态": ["市盈率", "市盈率(动态)"],
            "市净率": ["市净率"],
            "总市值": ["总市值"],
            "流通市值": ["流通市值"]
        }
    }

    # 数据完整性检查字段
    COMPLETENESS_FIELDS = {
        "realtime": ["最新价", "涨跌幅", "成交量(手)", "成交额", "市盈率-动态", "市净率"],
        "historical": ["开盘", "收盘", "最高", "最低", "成交量", "涨跌幅"],
        "fund_flow": ["主力净流入", "超大单净流入", "大单净流入"],
        "technical": ["MA5", "MA10", "MA20"]
    }

    # 异常值阈值
    ANOMALY_THRESHOLDS = {
        "涨跌幅": (-11, 11),  # A股涨跌停限制
        "市盈率-动态": (-1000, 10000),
        "市净率": (0, 1000),
        "换手率": (0, 100)
    }

    def __init__(self, stock_code: str, data_type: str = "realtime"):
        """
        初始化验证器

        Args:
            stock_code: 股票代码
            data_type: 数据类型 (realtime/historical/fund_flow/technical)
        """
        self.stock_code = stock_code.strip()
        if self.stock_code.startswith(("sh", "sz", "SH", "SZ")):
            self.stock_code = self.stock_code[2:]

        self.data_type = data_type
        self.validation_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.report = {
            "stock_code": self.stock_code,
            "data_type": data_type,
            "validation_time": self.validation_time,
            "checks": [],
            "issues": [],
            "warnings": [],
            "score": 100
        }

    def add_check(self, check_name: str, passed: bool, detail: str = ""):
        """添加检查项"""
        self.report["checks"].append({
            "name": check_name,
            "passed": passed,
            "detail": detail
        })
        if not passed:
            self.report["score"] = max(0, self.report["score"] - 10)

    def add_issue(self, level: str, message: str):
        """添加问题"""
        if level == "error":
            self.report["issues"].append(message)
            self.report["score"] = max(0, self.report["score"] - 20)
        else:
            self.report["warnings"].append(message)
            self.report["score"] = max(0, self.report["score"] - 5)

    def fetch_akshare_data(self) -> Dict:
        """获取AKShare数据"""
        try:
            if self.data_type == "realtime":
                return fetch_realtime_quote(self.stock_code)
            elif self.data_type == "historical":
                return fetch_historical_data(self.stock_code)
            elif self.data_type == "fund_flow":
                return fetch_fund_flow(self.stock_code)
            elif self.data_type == "technical":
                return fetch_technical_indicators(self.stock_code)
            else:
                return {"error": f"不支持的数据类型: {self.data_type}"}
        except Exception as e:
            return {"error": f"获取AKShare数据失败: {str(e)}"}

    def fetch_iwencai_data(self, query: str) -> Optional[Dict]:
        """获取问财数据"""
        try:
            if not os.path.exists(self.IWENCAI_SCRIPT):
                self.add_issue("warning", "问财脚本不存在，跳过对比验证")
                return None

            # 调用问财脚本
            result = subprocess.run(
                ["bash", self.IWENCAI_SCRIPT, "hithink-market-query", "1.0.0", query],
                capture_output=True,
                text=True,
                timeout=30,
                encoding='utf-8'
            )

            if result.returncode != 0:
                self.add_issue("warning", f"问财查询失败: {result.stderr[:200]}")
                return None

            # 尝试解析JSON输出
            try:
                return json.loads(result.stdout)
            except json.JSONDecodeError:
                # 如果不是JSON，返回原始文本
                return {"raw_output": result.stdout}

        except subprocess.TimeoutExpired:
            self.add_issue("warning", "问财查询超时")
            return None
        except Exception as e:
            self.add_issue("warning", f"问财查询异常: {str(e)}")
            return None

    def check_completeness(self, data: Dict) -> bool:
        """检查数据完整性"""
        if "error" in data:
            self.add_check("数据完整性", False, data["error"])
            return False

        required_fields = self.COMPLETENESS_FIELDS.get(self.data_type, [])
        if not required_fields:
            self.add_check("数据完整性", True, "无需检查的字段")
            return True

        # 获取实际数据
        if self.data_type == "realtime":
            actual_data = data.get("quote", {})
        elif self.data_type == "historical":
            actual_data = data.get("latest", {})
        else:
            actual_data = data

        missing_fields = []
        null_fields = []

        for field in required_fields:
            if field not in actual_data:
                missing_fields.append(field)
            elif actual_data[field] is None:
                null_fields.append(field)

        if missing_fields:
            self.add_issue("error", f"缺失字段: {', '.join(missing_fields)}")
            self.add_check("数据完整性", False, f"缺失{len(missing_fields)}个字段")
            return False
        elif null_fields:
            self.add_issue("warning", f"空值字段: {', '.join(null_fields)}")
            self.add_check("数据完整性", True, f"存在{len(null_fields)}个空值字段")
            return True
        else:
            self.add_check("数据完整性", True, f"所有{len(required_fields)}个必需字段均存在")
            return True

    def check_anomalies(self, data: Dict) -> bool:
        """检查数据异常值"""
        if "error" in data:
            return False

        has_anomaly = False
        anomalies = []

        # 获取实际数据
        if self.data_type == "realtime":
            actual_data = data.get("quote", {})
        elif self.data_type == "historical":
            actual_data = data.get("latest", {})
        else:
            actual_data = data

        for field, (min_val, max_val) in self.ANOMALY_THRESHOLDS.items():
            if field in actual_data and actual_data[field] is not None:
                value = actual_data[field]
                if isinstance(value, (int, float)):
                    if value < min_val or value > max_val:
                        anomalies.append(f"{field}={value} (正常范围: {min_val}~{max_val})")
                        has_anomaly = True

        if anomalies:
            self.add_issue("warning", f"异常值: {'; '.join(anomalies)}")
            self.add_check("异常值检查", False, f"发现{len(anomalies)}个异常值")
        else:
            self.add_check("异常值检查", True, "未发现异常值")

        return not has_anomaly

    def check_consistency(self, data: Dict) -> bool:
        """检查数据一致性"""
        if "error" in data:
            return False

        inconsistencies = []

        if self.data_type == "realtime":
            quote = data.get("quote", {})

            # 检查涨跌幅与涨跌额一致性
            price = quote.get("最新价")
            change = quote.get("涨跌额")
            prev_close = quote.get("昨收")

            if price and change and prev_close:
                expected_change = round(price - prev_close, 2)
                if abs(change - expected_change) > 0.02:
                    inconsistencies.append(
                        f"涨跌额不一致: 实际={change}, 计算值={expected_change}"
                    )

            # 检查最高最低价一致性
            high = quote.get("最高")
            low = quote.get("最低")
            open_price = quote.get("今开")

            if high and low and open_price:
                if high < low:
                    inconsistencies.append(f"最高价({high})低于最低价({low})")
                if open_price > high or open_price < low:
                    inconsistencies.append(
                        f"开盘价({open_price})不在最高({high})最低({low})范围内"
                    )

        elif self.data_type == "historical":
            latest = data.get("latest", {})

            # 检查OHLC一致性
            open_p = latest.get("开盘")
            close = latest.get("收盘")
            high = latest.get("最高")
            low = latest.get("最低")

            if all([open_p, close, high, low]):
                if high < max(open_p, close) or low > min(open_p, close):
                    inconsistencies.append("K线数据OHLC逻辑不一致")

        if inconsistencies:
            self.add_issue("warning", f"数据不一致: {'; '.join(inconsistencies)}")
            self.add_check("数据一致性", False, f"发现{len(inconsistencies)}处不一致")
            return False
        else:
            self.add_check("数据一致性", True, "数据逻辑一致")
            return True

    def compare_with_iwencai(self, akshare_data: Dict) -> Dict:
        """与问财数据对比"""
        comparison = {
            "fields_compared": 0,
            "fields_matched": 0,
            "differences": []
        }

        if "error" in akshare_data:
            return comparison

        # 构建问财查询
        stock_name_query = f"{self.stock_code}最新行情"
        iwencai_data = self.fetch_iwencai_data(stock_name_query)

        if not iwencai_data or "raw_output" in iwencai_data:
            self.add_check("问财对比", False, "无法获取问财数据进行对比")
            return comparison

        # 获取AKShare数据
        if self.data_type == "realtime":
            ak_quote = akshare_data.get("quote", {})
        else:
            ak_quote = akshare_data

        # 获取映射字段
        field_map = self.FIELD_MAPPING.get(self.data_type, {})

        for ak_field, iwencai_fields in field_map.items():
            if ak_field in ak_quote and ak_quote[ak_field] is not None:
                ak_value = ak_quote[ak_field]

                # 在问财数据中查找对应字段
                for iw_field in iwencai_fields:
                    if iw_field in iwencai_data:
                        iw_value = iwencai_data[iw_field]
                        comparison["fields_compared"] += 1

                        # 比较值
                        if isinstance(ak_value, (int, float)) and isinstance(iw_value, (int, float)):
                            diff = abs(ak_value - iw_value)
                            threshold = max(abs(ak_value) * 0.01, 0.01)  # 1%误差或0.01

                            if diff <= threshold:
                                comparison["fields_matched"] += 1
                            else:
                                comparison["differences"].append({
                                    "field": ak_field,
                                    "akshare_value": ak_value,
                                    "iwencai_value": iw_value,
                                    "diff": round(diff, 4),
                                    "diff_pct": round(diff / max(abs(ak_value), 0.01) * 100, 2)
                                })
                        break

        # 生成对比结论
        if comparison["fields_compared"] > 0:
            match_rate = comparison["fields_matched"] / comparison["fields_compared"] * 100
            if match_rate >= 90:
                self.add_check("问财对比", True, f"匹配率: {match_rate:.1f}%")
            else:
                self.add_check("问财对比", False, f"匹配率: {match_rate:.1f}%")
                self.add_issue("warning", f"与问财数据差异较大，匹配率仅{match_rate:.1f}%")

        return comparison

    def validate(self) -> Dict:
        """执行完整验证"""
        print(f"开始验证 {self.stock_code} 的 {self.DATA_TYPES.get(self.data_type, self.data_type)} 数据...")

        # 1. 获取AKShare数据
        akshare_data = self.fetch_akshare_data()

        if "error" in akshare_data:
            self.add_issue("error", f"AKShare数据获取失败: {akshare_data['error']}")
            self.report["akshare_data"] = None
            self.report["validation_result"] = "FAILED"
            return self.report

        self.report["akshare_data"] = akshare_data

        # 2. 检查数据完整性
        self.check_completeness(akshare_data)

        # 3. 检查异常值
        self.check_anomalies(akshare_data)

        # 4. 检查数据一致性
        self.check_consistency(akshare_data)

        # 5. 与问财数据对比
        comparison = self.compare_with_iwencai(akshare_data)
        self.report["iwencai_comparison"] = comparison

        # 6. 计算最终评分
        if self.report["score"] >= 80:
            self.report["validation_result"] = "PASSED"
        elif self.report["score"] >= 60:
            self.report["validation_result"] = "WARNING"
        else:
            self.report["validation_result"] = "FAILED"

        return self.report


def format_report(report: Dict) -> str:
    """格式化验证报告"""
    lines = []
    lines.append("=" * 70)
    lines.append("AKShare 数据质量验证报告")
    lines.append("=" * 70)
    lines.append(f"股票代码: {report['stock_code']}")
    lines.append(f"数据类型: {DataValidator.DATA_TYPES.get(report['data_type'], report['data_type'])}")
    lines.append(f"验证时间: {report['validation_time']}")
    lines.append("-" * 70)

    # 验证结果
    result = report["validation_result"]
    score = report["score"]

    if result == "PASSED":
        status_icon = "PASS"
    elif result == "WARNING":
        status_icon = "WARN"
    else:
        status_icon = "FAIL"

    lines.append(f"\n验证结果: {status_icon} (评分: {score}/100)")
    lines.append("-" * 70)

    # 检查项详情
    lines.append("\n[检查项]")
    for check in report["checks"]:
        status = "PASS" if check["passed"] else "FAIL"
        detail = f" - {check['detail']}" if check["detail"] else ""
        lines.append(f"  [{status}] {check['name']}{detail}")

    # 问题和警告
    if report["issues"]:
        lines.append("\n[问题]")
        for issue in report["issues"]:
            lines.append(f"  * {issue}")

    if report["warnings"]:
        lines.append("\n[警告]")
        for warning in report["warnings"]:
            lines.append(f"  * {warning}")

    # 问财对比详情
    comparison = report.get("iwencai_comparison", {})
    if comparison.get("fields_compared", 0) > 0:
        lines.append("\n[问财数据对比]")
        lines.append(f"  对比字段数: {comparison['fields_compared']}")
        lines.append(f"  匹配字段数: {comparison['fields_matched']}")
        match_rate = comparison['fields_matched'] / comparison['fields_compared'] * 100
        lines.append(f"  匹配率: {match_rate:.1f}%")

        if comparison.get("differences"):
            lines.append("\n  差异详情:")
            for diff in comparison["differences"]:
                lines.append(f"    - {diff['field']}:")
                lines.append(f"        AKShare: {diff['akshare_value']}")
                lines.append(f"        问财: {diff['iwencai_value']}")
                lines.append(f"        差异: {diff['diff']} ({diff['diff_pct']}%)")

    # AKShare数据摘要
    akshare_data = report.get("akshare_data")
    if akshare_data and "error" not in akshare_data:
        lines.append("\n[AKShare数据摘要]")
        if report["data_type"] == "realtime":
            quote = akshare_data.get("quote", {})
            lines.append(f"  股票名称: {quote.get('名称', 'N/A')}")
            lines.append(f"  最新价: {quote.get('最新价', 'N/A')}")
            lines.append(f"  涨跌幅: {quote.get('涨跌幅', 'N/A')}%")
            lines.append(f"  成交量: {quote.get('成交量(手)', 'N/A')} 手")
            lines.append(f"  成交额: {quote.get('成交额', 'N/A')} 元")
        elif report["data_type"] == "historical":
            lines.append(f"  数据条数: {akshare_data.get('total_records', 'N/A')}")
            lines.append(f"  时间范围: {akshare_data.get('start_date', 'N/A')} 至 {akshare_data.get('end_date', 'N/A')}")

    lines.append("\n" + "=" * 70)
    return "\n".join(lines)


def main():
    """主函数"""
    if len(sys.argv) < 2:
        print("用法: python validate_data.py <股票代码> [数据类型]")
        print()
        print("数据类型:")
        print("  realtime   - 实时行情 (默认)")
        print("  historical - 历史K线")
        print("  fund_flow  - 资金流向")
        print("  technical  - 技术指标")
        print()
        print("示例:")
        print("  python validate_data.py 300227")
        print("  python validate_data.py 300227 realtime")
        print("  python validate_data.py 300227 historical")
        sys.exit(1)

    stock_code = sys.argv[1]
    data_type = sys.argv[2] if len(sys.argv) > 2 else "realtime"

    # 验证数据类型
    if data_type not in DataValidator.DATA_TYPES:
        print(f"错误: 不支持的数据类型 '{data_type}'")
        print(f"支持的类型: {', '.join(DataValidator.DATA_TYPES.keys())}")
        sys.exit(1)

    # 创建验证器并执行验证
    validator = DataValidator(stock_code, data_type)
    report = validator.validate()

    # 输出报告
    print(format_report(report))

    # 返回验证结果
    if report["validation_result"] == "FAILED":
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
