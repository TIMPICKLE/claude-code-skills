#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
数据质量监控示例脚本
演示如何使用 monitor_data_quality.py 进行数据质量监控
"""

import sys
import os

# 添加脚本目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))

from monitor_data_quality import DataQualityMonitor, ScheduledMonitor


def example_single_monitor():
    """示例1: 单次监控"""
    print("=" * 60)
    print("示例1: 单次监控")
    print("=" * 60)

    # 创建监控器
    monitor = DataQualityMonitor(
        stock_codes=['300227', '688271'],
        data_types=['realtime', 'historical']
    )

    # 执行监控
    report = monitor.run_monitor()

    # 输出文本报告
    print(monitor.generate_report('text'))

    # 保存JSON报告
    filepath = monitor.save_report('json')
    print(f"\nJSON报告已保存到: {filepath}")


def example_scheduled_monitor():
    """示例2: 定时监控"""
    print("=" * 60)
    print("示例2: 定时监控 (每5分钟执行一次)")
    print("=" * 60)

    # 创建定时监控器
    scheduler = ScheduledMonitor(
        stock_codes=['300227'],
        interval_minutes=5
    )

    # 启动定时监控
    scheduler.start()

    try:
        # 运行30秒后停止
        import time
        time.sleep(30)
    except KeyboardInterrupt:
        pass
    finally:
        scheduler.stop()
        print("\n定时监控已停止")


def example_custom_check():
    """示例3: 自定义检查"""
    print("=" * 60)
    print("示例3: 自定义检查")
    print("=" * 60)

    # 创建监控器
    monitor = DataQualityMonitor(['300227'], ['realtime'])

    # 获取数据
    data = monitor._fetch_data('300227', 'realtime')

    if 'error' not in data:
        # 执行各项检查
        completeness_ok, completeness_issues = monitor.check_completeness(data, 'realtime')
        timeliness_ok, timeliness_issues = monitor.check_timeliness(data, 'realtime')
        accuracy_ok, accuracy_issues = monitor.check_accuracy(data, 'realtime')
        anomalies_ok, anomalies_issues = monitor.check_anomalies(data, 'realtime')

        print(f"数据完整性: {'通过' if completeness_ok else '失败'}")
        if completeness_issues:
            print(f"  问题: {completeness_issues}")

        print(f"数据时效性: {'通过' if timeliness_ok else '失败'}")
        if timeliness_issues:
            print(f"  问题: {timeliness_issues}")

        print(f"数据准确性: {'通过' if accuracy_ok else '失败'}")
        if accuracy_issues:
            print(f"  问题: {accuracy_issues}")

        print(f"异常值检测: {'通过' if anomalies_ok else '失败'}")
        if anomalies_issues:
            print(f"  问题: {anomalies_issues}")
    else:
        print(f"数据获取失败: {data['error']}")


def example_generate_html_report():
    """示例4: 生成HTML报告"""
    print("=" * 60)
    print("示例4: 生成HTML报告")
    print("=" * 60)

    # 创建监控器
    monitor = DataQualityMonitor(['300227'], ['realtime'])

    # 执行监控
    monitor.run_monitor()

    # 生成HTML报告
    html_report = monitor.generate_report('html')

    # 保存HTML报告
    filepath = monitor.save_report('html')
    print(f"HTML报告已保存到: {filepath}")

    # 在浏览器中打开（Windows）
    if sys.platform == 'win32':
        os.startfile(filepath)
        print("已在浏览器中打开报告")


def main():
    """主函数"""
    print("AKShare 数据质量监控示例")
    print("=" * 60)

    while True:
        print("\n请选择示例:")
        print("1. 单次监控")
        print("2. 定时监控")
        print("3. 自定义检查")
        print("4. 生成HTML报告")
        print("0. 退出")

        choice = input("\n请输入选择 (0-4): ").strip()

        if choice == '1':
            example_single_monitor()
        elif choice == '2':
            example_scheduled_monitor()
        elif choice == '3':
            example_custom_check()
        elif choice == '4':
            example_generate_html_report()
        elif choice == '0':
            print("退出程序")
            break
        else:
            print("无效选择，请重新输入")


if __name__ == '__main__':
    main()
