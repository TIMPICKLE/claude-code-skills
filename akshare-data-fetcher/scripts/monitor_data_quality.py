#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
数据质量监控脚本
- 定期检查数据完整性、时效性、准确性、异常值
- 生成数据质量报告
- 支持定时任务调度
"""

import sys
import os
import json
import time
import signal
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from pathlib import Path
import threading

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

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('data_quality_monitor.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


class DataQualityMonitor:
    """数据质量监控器"""

    # 监控的数据类型
    DATA_TYPES = {
        "realtime": "实时行情",
        "historical": "历史K线",
        "fund_flow": "资金流向",
        "technical": "技术指标"
    }

    # 数据完整性检查字段
    COMPLETENESS_FIELDS = {
        "realtime": ["最新价", "涨跌幅", "成交量(手)", "成交额", "市盈率-动态", "市净率"],
        "historical": ["开盘", "收盘", "最高", "最低", "成交量", "涨跌幅"],
        "fund_flow": ["主力净流入", "超大单净流入", "大单净流入"],
        "technical": ["MA5", "MA10", "MA20"]
    }

    # 数据时效性阈值（分钟）
    TIMELINESS_THRESHOLDS = {
        "realtime": 5,  # 实时数据5分钟内有效
        "historical": 1440,  # 历史数据1天内有效
        "fund_flow": 30,  # 资金流向30分钟内有效
        "technical": 60  # 技术指标1小时内有效
    }

    # 异常值阈值
    ANOMALY_THRESHOLDS = {
        "涨跌幅": (-11, 11),  # A股涨跌停限制
        "市盈率-动态": (-1000, 10000),
        "市净率": (0, 1000),
        "换手率": (0, 100)
    }

    # 报告输出目录
    REPORT_DIR = Path.home() / ".claude" / "skills" / "akshare-data-fetcher" / "reports"

    def __init__(self, stock_codes: List[str], data_types: Optional[List[str]] = None):
        """
        初始化监控器

        Args:
            stock_codes: 要监控的股票代码列表
            data_types: 要监控的数据类型列表，默认为所有类型
        """
        self.stock_codes = [code.strip() for code in stock_codes]
        self.data_types = data_types or list(self.DATA_TYPES.keys())
        self.monitor_time = datetime.now()
        self.report = {
            "monitor_time": self.monitor_time.strftime("%Y-%m-%d %H:%M:%S"),
            "stock_codes": self.stock_codes,
            "data_types": self.data_types,
            "results": {},
            "summary": {
                "total_checks": 0,
                "passed_checks": 0,
                "failed_checks": 0,
                "warnings": 0,
                "overall_score": 100
            }
        }

        # 确保报告目录存在
        self.REPORT_DIR.mkdir(parents=True, exist_ok=True)

    def _fetch_data(self, stock_code: str, data_type: str) -> Dict:
        """获取指定类型的数据"""
        try:
            if data_type == "realtime":
                return fetch_realtime_quote(stock_code)
            elif data_type == "historical":
                return fetch_historical_data(stock_code)
            elif data_type == "fund_flow":
                return fetch_fund_flow(stock_code)
            elif data_type == "technical":
                return fetch_technical_indicators(stock_code)
            else:
                return {"error": f"不支持的数据类型: {data_type}"}
        except Exception as e:
            return {"error": f"获取数据失败: {str(e)}"}

    def check_completeness(self, data: Dict, data_type: str) -> Tuple[bool, List[str]]:
        """
        检查数据完整性

        Args:
            data: 数据字典
            data_type: 数据类型

        Returns:
            Tuple[bool, List[str]]: (是否通过, 问题列表)
        """
        if "error" in data:
            return False, [data["error"]]

        required_fields = self.COMPLETENESS_FIELDS.get(data_type, [])
        if not required_fields:
            return True, []

        # 获取实际数据
        if data_type == "realtime":
            actual_data = data.get("quote", {})
        elif data_type == "historical":
            actual_data = data.get("latest", {})
        else:
            actual_data = data

        issues = []
        for field in required_fields:
            if field not in actual_data:
                issues.append(f"缺失字段: {field}")
            elif actual_data[field] is None:
                issues.append(f"空值字段: {field}")

        return len(issues) == 0, issues

    def check_timeliness(self, data: Dict, data_type: str) -> Tuple[bool, List[str]]:
        """
        检查数据时效性

        Args:
            data: 数据字典
            data_type: 数据类型

        Returns:
            Tuple[bool, List[str]]: (是否通过, 问题列表)
        """
        if "error" in data:
            return False, [data["error"]]

        issues = []
        threshold_minutes = self.TIMELINESS_THRESHOLDS.get(data_type, 60)

        # 获取数据时间
        fetch_time_str = data.get("fetch_time")
        if not fetch_time_str:
            issues.append("缺少数据获取时间")
            return False, issues

        try:
            fetch_time = datetime.strptime(fetch_time_str, "%Y-%m-%d %H:%M:%S")
            time_diff = datetime.now() - fetch_time
            time_diff_minutes = time_diff.total_seconds() / 60

            if time_diff_minutes > threshold_minutes:
                issues.append(
                    f"数据已过期: {time_diff_minutes:.1f}分钟 "
                    f"(阈值: {threshold_minutes}分钟)"
                )
                return False, issues
        except ValueError:
            issues.append(f"时间格式错误: {fetch_time_str}")
            return False, issues

        return True, issues

    def check_accuracy(self, data: Dict, data_type: str) -> Tuple[bool, List[str]]:
        """
        检查数据准确性

        Args:
            data: 数据字典
            data_type: 数据类型

        Returns:
            Tuple[bool, List[str]]: (是否通过, 问题列表)
        """
        if "error" in data:
            return False, [data["error"]]

        issues = []

        # 获取实际数据
        if data_type == "realtime":
            actual_data = data.get("quote", {})
        elif data_type == "historical":
            actual_data = data.get("latest", {})
        else:
            actual_data = data

        # 检查数值合理性
        if data_type == "realtime":
            # 检查价格合理性
            price = actual_data.get("最新价")
            if price is not None and isinstance(price, (int, float)):
                if price <= 0:
                    issues.append(f"价格异常: {price}")
                elif price > 100000:  # 股价超过10万可能是异常
                    issues.append(f"价格过高: {price}")

            # 检查涨跌幅合理性
            change_pct = actual_data.get("涨跌幅")
            if change_pct is not None and isinstance(change_pct, (int, float)):
                if abs(change_pct) > 11:  # A股涨跌停限制
                    issues.append(f"涨跌幅异常: {change_pct}%")

            # 检查成交量合理性
            volume = actual_data.get("成交量(手)")
            if volume is not None and isinstance(volume, (int, float)):
                if volume < 0:
                    issues.append(f"成交量异常: {volume}")

        elif data_type == "historical":
            # 检查K线数据合理性
            open_p = actual_data.get("开盘")
            close = actual_data.get("收盘")
            high = actual_data.get("最高")
            low = actual_data.get("最低")

            if all([open_p, close, high, low]):
                if high < max(open_p, close) or low > min(open_p, close):
                    issues.append("K线数据OHLC逻辑不一致")

        return len(issues) == 0, issues

    def check_anomalies(self, data: Dict, data_type: str) -> Tuple[bool, List[str]]:
        """
        检查异常值

        Args:
            data: 数据字典
            data_type: 数据类型

        Returns:
            Tuple[bool, List[str]]: (是否通过, 问题列表)
        """
        if "error" in data:
            return False, [data["error"]]

        issues = []

        # 获取实际数据
        if data_type == "realtime":
            actual_data = data.get("quote", {})
        elif data_type == "historical":
            actual_data = data.get("latest", {})
        else:
            actual_data = data

        for field, (min_val, max_val) in self.ANOMALY_THRESHOLDS.items():
            if field in actual_data and actual_data[field] is not None:
                value = actual_data[field]
                if isinstance(value, (int, float)):
                    if value < min_val or value > max_val:
                        issues.append(
                            f"异常值: {field}={value} "
                            f"(正常范围: {min_val}~{max_val})"
                        )

        return len(issues) == 0, issues

    def monitor_stock(self, stock_code: str) -> Dict:
        """
        监控单只股票的数据质量

        Args:
            stock_code: 股票代码

        Returns:
            Dict: 监控结果
        """
        result = {
            "stock_code": stock_code,
            "monitor_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "data_types": {},
            "overall_score": 100,
            "issues": []
        }

        for data_type in self.data_types:
            logger.info(f"检查 {stock_code} 的 {self.DATA_TYPES.get(data_type, data_type)} 数据...")

            # 获取数据
            data = self._fetch_data(stock_code, data_type)

            # 执行各项检查
            completeness_ok, completeness_issues = self.check_completeness(data, data_type)
            timeliness_ok, timeliness_issues = self.check_timeliness(data, data_type)
            accuracy_ok, accuracy_issues = self.check_accuracy(data, data_type)
            anomalies_ok, anomalies_issues = self.check_anomalies(data, data_type)

            # 计算该数据类型的得分
            type_score = 100
            if not completeness_ok:
                type_score -= 25
            if not timeliness_ok:
                type_score -= 25
            if not accuracy_ok:
                type_score -= 25
            if not anomalies_ok:
                type_score -= 25

            # 收集所有问题
            all_issues = (
                completeness_issues +
                timeliness_issues +
                accuracy_issues +
                anomalies_issues
            )

            # 保存结果
            result["data_types"][data_type] = {
                "name": self.DATA_TYPES.get(data_type, data_type),
                "score": max(0, type_score),
                "checks": {
                    "completeness": {"passed": completeness_ok, "issues": completeness_issues},
                    "timeliness": {"passed": timeliness_ok, "issues": timeliness_issues},
                    "accuracy": {"passed": accuracy_ok, "issues": accuracy_issues},
                    "anomalies": {"passed": anomalies_ok, "issues": anomalies_issues}
                },
                "data": data if "error" not in data else None
            }

            # 更新总体得分
            result["overall_score"] = min(result["overall_score"], max(0, type_score))
            result["issues"].extend(all_issues)

            # 更新统计
            self.report["summary"]["total_checks"] += 4
            if completeness_ok:
                self.report["summary"]["passed_checks"] += 1
            else:
                self.report["summary"]["failed_checks"] += 1
            if timeliness_ok:
                self.report["summary"]["passed_checks"] += 1
            else:
                self.report["summary"]["failed_checks"] += 1
            if accuracy_ok:
                self.report["summary"]["passed_checks"] += 1
            else:
                self.report["summary"]["failed_checks"] += 1
            if anomalies_ok:
                self.report["summary"]["passed_checks"] += 1
            else:
                self.report["summary"]["failed_checks"] += 1

        return result

    def run_monitor(self) -> Dict:
        """
        执行完整的数据质量监控

        Returns:
            Dict: 监控报告
        """
        logger.info(f"开始数据质量监控，股票: {self.stock_codes}")
        logger.info(f"监控数据类型: {', '.join(self.data_types)}")

        for stock_code in self.stock_codes:
            logger.info(f"监控股票: {stock_code}")
            result = self.monitor_stock(stock_code)
            self.report["results"][stock_code] = result

        # 计算总体得分
        if self.report["results"]:
            scores = [r["overall_score"] for r in self.report["results"].values()]
            self.report["summary"]["overall_score"] = sum(scores) / len(scores)

        # 收集所有警告
        for result in self.report["results"].values():
            self.report["summary"]["warnings"] += len(result["issues"])

        logger.info("数据质量监控完成")
        return self.report

    def generate_report(self, output_format: str = "text") -> str:
        """
        生成监控报告

        Args:
            output_format: 输出格式 (text/json/html)

        Returns:
            str: 格式化的报告
        """
        if output_format == "json":
            return json.dumps(self.report, ensure_ascii=False, indent=2)
        elif output_format == "html":
            return self._generate_html_report()
        else:
            return self._generate_text_report()

    def _generate_text_report(self) -> str:
        """生成文本格式报告"""
        lines = []
        lines.append("=" * 80)
        lines.append("AKShare 数据质量监控报告")
        lines.append("=" * 80)
        lines.append(f"监控时间: {self.report['monitor_time']}")
        lines.append(f"监控股票: {', '.join(self.report['stock_codes'])}")
        lines.append(f"监控类型: {', '.join(self.report['data_types'])}")
        lines.append("-" * 80)

        # 总体摘要
        summary = self.report["summary"]
        lines.append("\n[总体摘要]")
        lines.append(f"  总检查项: {summary['total_checks']}")
        lines.append(f"  通过检查: {summary['passed_checks']}")
        lines.append(f"  失败检查: {summary['failed_checks']}")
        lines.append(f"  警告数量: {summary['warnings']}")
        lines.append(f"  总体评分: {summary['overall_score']:.1f}/100")

        # 评分状态
        score = summary['overall_score']
        if score >= 90:
            status = "优秀"
        elif score >= 80:
            status = "良好"
        elif score >= 60:
            status = "一般"
        else:
            status = "较差"
        lines.append(f"  质量状态: {status}")

        lines.append("-" * 80)

        # 各股票详细结果
        for stock_code, result in self.report["results"].items():
            lines.append(f"\n[股票: {stock_code}]")
            lines.append(f"  总体评分: {result['overall_score']:.1f}/100")

            for data_type, type_result in result["data_types"].items():
                lines.append(f"\n  数据类型: {type_result['name']}")
                lines.append(f"    评分: {type_result['score']}/100")

                # 各项检查结果
                checks = type_result["checks"]
                for check_name, check_result in checks.items():
                    status = "PASS" if check_result["passed"] else "FAIL"
                    lines.append(f"    [{status}] {check_name}")

                    if check_result["issues"]:
                        for issue in check_result["issues"]:
                            lines.append(f"      - {issue}")

            # 汇总问题
            if result["issues"]:
                lines.append(f"\n  问题汇总:")
                for issue in result["issues"]:
                    lines.append(f"    * {issue}")

        lines.append("\n" + "=" * 80)
        return "\n".join(lines)

    def _generate_html_report(self) -> str:
        """生成HTML格式报告"""
        html = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>数据质量监控报告</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        .header {{ background-color: #f0f0f0; padding: 10px; }}
        .summary {{ margin: 20px 0; }}
        .stock {{ border: 1px solid #ddd; margin: 10px 0; padding: 10px; }}
        .check {{ margin: 5px 0; padding: 5px; }}
        .pass {{ color: green; }}
        .fail {{ color: red; }}
        .warning {{ color: orange; }}
        table {{ border-collapse: collapse; width: 100%; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background-color: #f2f2f2; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>AKShare 数据质量监控报告</h1>
        <p>监控时间: {self.report['monitor_time']}</p>
        <p>监控股票: {', '.join(self.report['stock_codes'])}</p>
    </div>

    <div class="summary">
        <h2>总体摘要</h2>
        <table>
            <tr>
                <th>指标</th>
                <th>数值</th>
            </tr>
            <tr>
                <td>总检查项</td>
                <td>{self.report['summary']['total_checks']}</td>
            </tr>
            <tr>
                <td>通过检查</td>
                <td>{self.report['summary']['passed_checks']}</td>
            </tr>
            <tr>
                <td>失败检查</td>
                <td>{self.report['summary']['failed_checks']}</td>
            </tr>
            <tr>
                <td>警告数量</td>
                <td>{self.report['summary']['warnings']}</td>
            </tr>
            <tr>
                <td>总体评分</td>
                <td>{self.report['summary']['overall_score']:.1f}/100</td>
            </tr>
        </table>
    </div>
"""

        # 各股票详细结果
        for stock_code, result in self.report["results"].items():
            html += f"""
    <div class="stock">
        <h2>股票: {stock_code}</h2>
        <p>总体评分: {result['overall_score']:.1f}/100</p>
"""
            for data_type, type_result in result["data_types"].items():
                html += f"""
        <h3>{type_result['name']}</h3>
        <p>评分: {type_result['score']}/100</p>
"""
                checks = type_result["checks"]
                for check_name, check_result in checks.items():
                    status_class = "pass" if check_result["passed"] else "fail"
                    status_text = "通过" if check_result["passed"] else "失败"
                    html += f"""
        <div class="check {status_class}">
            <strong>{check_name}:</strong> {status_text}
"""
                    if check_result["issues"]:
                        html += "<ul>"
                        for issue in check_result["issues"]:
                            html += f"<li>{issue}</li>"
                        html += "</ul>"
                    html += "</div>"

            html += "</div>"

        html += """
</body>
</html>
"""
        return html

    def save_report(self, output_format: str = "text") -> str:
        """
        保存报告到文件

        Args:
            output_format: 输出格式 (text/json/html)

        Returns:
            str: 保存的文件路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"data_quality_report_{timestamp}.{output_format}"
        filepath = self.REPORT_DIR / filename

        report_content = self.generate_report(output_format)

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(report_content)

        logger.info(f"报告已保存到: {filepath}")
        return str(filepath)


class ScheduledMonitor:
    """定时监控调度器"""

    def __init__(self, stock_codes: List[str], interval_minutes: int = 30):
        """
        初始化调度器

        Args:
            stock_codes: 要监控的股票代码列表
            interval_minutes: 监控间隔（分钟）
        """
        self.stock_codes = stock_codes
        self.interval_minutes = interval_minutes
        self.running = False
        self.thread = None

    def _monitor_loop(self):
        """监控循环"""
        while self.running:
            try:
                logger.info(f"执行定时监控，间隔: {self.interval_minutes}分钟")

                # 创建监控器并执行监控
                monitor = DataQualityMonitor(self.stock_codes)
                report = monitor.run_monitor()

                # 保存报告
                monitor.save_report("json")
                monitor.save_report("text")

                # 输出摘要
                summary = report["summary"]
                logger.info(
                    f"监控完成 - "
                    f"总体评分: {summary['overall_score']:.1f}, "
                    f"通过: {summary['passed_checks']}, "
                    f"失败: {summary['failed_checks']}, "
                    f"警告: {summary['warnings']}"
                )

                # 等待下一次监控
                time.sleep(self.interval_minutes * 60)

            except Exception as e:
                logger.error(f"监控异常: {e}")
                time.sleep(60)  # 异常后等待1分钟重试

    def start(self):
        """启动定时监控"""
        if self.running:
            logger.warning("监控已在运行中")
            return

        self.running = True
        self.thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.thread.start()
        logger.info(f"定时监控已启动，间隔: {self.interval_minutes}分钟")

    def stop(self):
        """停止定时监控"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        logger.info("定时监控已停止")


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description="AKShare 数据质量监控")
    parser.add_argument(
        "stock_codes",
        nargs="+",
        help="要监控的股票代码"
    )
    parser.add_argument(
        "--types",
        nargs="+",
        choices=["realtime", "historical", "fund_flow", "technical"],
        help="要监控的数据类型"
    )
    parser.add_argument(
        "--format",
        choices=["text", "json", "html"],
        default="text",
        help="输出格式"
    )
    parser.add_argument(
        "--save",
        action="store_true",
        help="保存报告到文件"
    )
    parser.add_argument(
        "--schedule",
        type=int,
        metavar="MINUTES",
        help="定时监控间隔（分钟）"
    )

    args = parser.parse_args()

    # 清理股票代码
    stock_codes = []
    for code in args.stock_codes:
        code = code.strip()
        if code.startswith(("sh", "sz", "SH", "SZ")):
            code = code[2:]
        stock_codes.append(code)

    # 定时监控模式
    if args.schedule:
        logger.info(f"启动定时监控模式，间隔: {args.schedule}分钟")
        scheduler = ScheduledMonitor(stock_codes, args.schedule)
        scheduler.start()

        try:
            # 保持主线程运行
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("收到中断信号，停止监控...")
            scheduler.stop()
            sys.exit(0)

    # 单次监控模式
    else:
        monitor = DataQualityMonitor(stock_codes, args.types)
        report = monitor.run_monitor()

        # 输出报告
        print(monitor.generate_report(args.format))

        # 保存报告
        if args.save:
            filepath = monitor.save_report(args.format)
            print(f"\n报告已保存到: {filepath}")

        # 返回状态码
        if report["summary"]["overall_score"] < 60:
            sys.exit(1)
        else:
            sys.exit(0)


if __name__ == "__main__":
    main()
