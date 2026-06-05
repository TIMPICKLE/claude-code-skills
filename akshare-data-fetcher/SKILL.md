# AKShare Data Fetcher

## 技能信息

- **名称**: akshare-data-fetcher
- **版本**: 1.0.0
- **功能**: 使用 AKShare 获取 A 股市场数据，包括资金流向、技术指标、历史数据等
- **数据源**: AKShare (免费开源金融数据接口库)

## 功能概述

AKShare 是一个免费的 Python 金融数据接口库，用于补充问财数据的不足，提供以下数据类型：

| 数据类型 | 说明 | 脚本 |
|---------|------|------|
| 资金流向 | 主力资金、北向资金、板块资金流向 | `fetch_money_flow.py` |
| 技术指标 | MACD、KDJ、RSI、布林带等 | `fetch_technical.py` |
| 历史 K 线 | 日线、周线、月线历史行情 | `fetch_kline.py` |
| 实时行情 | 实时股价、涨跌幅、成交量 | `fetch_realtime.py` |

## 调用方式

```bash
python scripts/<script_name>.py <参数>
```

### 参数说明

#### fetch_moneyflow.py - 资金流向

```bash
# 个股资金流向
python scripts/fetch_moneyflow.py --stock 688271 --type individual

# 北向资金
python scripts/fetch_moneyflow.py --type northbound

# 板块资金流向
python scripts/fetch_moneyflow.py --type sector --top 10
```

#### fetch_technical.py - 技术指标

```bash
# 获取个股技术指标
python scripts/fetch_technical.py --stock 688271 --indicators macd,kdj,rsi

# 指定时间周期
python scripts/fetch_technical.py --stock 688271 --period daily --indicators all
```

#### fetch_kline.py - 历史 K 线

```bash
# 获取日线数据
python scripts/fetch_kline.py --stock 688271 --period daily --start 2024-01-01

# 获取周线数据
python scripts/fetch_kline.py --stock 688271 --period weekly --start 2024-01-01

# 导出为 CSV
python scripts/fetch_kline.py --stock 688271 --period daily --output data.csv
```

#### fetch_realtime.py - 实时行情

```bash
# 获取单只股票实时行情
python scripts/fetch_realtime.py --stock 688271

# 批量获取
python scripts/fetch_realtime.py --stocks 688271,600519,300750
```

#### monitor_data_quality.py - 数据质量监控

```bash
# 单次监控单只股票
python scripts/monitor_data_quality.py 300227

# 监控多只股票
python scripts/monitor_data_quality.py 300227 688271 600519

# 指定监控的数据类型
python scripts/monitor_data_quality.py 300227 --types realtime historical

# 输出JSON格式报告
python scripts/monitor_data_quality.py 300227 --format json

# 保存报告到文件
python scripts/monitor_data_quality.py 300227 --save

# 定时监控（每30分钟执行一次）
python scripts/monitor_data_quality.py 300227 --schedule 30
```

#### 批处理脚本 (Windows)

```bash
# 使用默认参数运行
scripts\run_monitor.bat

# 指定股票代码和间隔
scripts\run_monitor.bat 300227 30

# 显示帮助
scripts\run_monitor.bat --help
```

#### PowerShell脚本 (Windows)

```powershell
# 使用默认参数运行
.\scripts\run_monitor.ps1

# 指定参数
.\scripts\run_monitor.ps1 -StockCode 300227 -Interval 30 -Save

# 显示帮助
.\scripts\run_monitor.ps1 -Help
```

## 依赖安装

```bash
pip install akshare pandas numpy ta-lib
```

## 与问财技能的配合使用

1. **数据互补**: 问财擅长选股筛选，AKShare 擅长获取详细历史数据和技术指标
2. **典型流程**:
   - 用 `hithink-astock-selector` 筛选出候选股票
   - 用 `akshare-data-fetcher` 获取详细资金流向和技术面数据
   - 综合分析后做出决策

3. **示例场景**:

```bash
# 1. 用问财筛选低估值半导体股票
bash ~/.claude/skills/iwencai-query/scripts/iwencai.sh hithink-astock-selector 1.0.0 "市盈率低于20的半导体股票"

# 2. 用 AKShare 获取候选股的技术指标
python scripts/fetch_technical.py --stock 688271 --indicators macd,kdj,rsi

# 3. 用 AKShare 获取资金流向
python scripts/fetch_moneyflow.py --stock 688271 --type individual
```

## 注意事项

1. **免费数据源**: AKShare 是开源免费的，无需 API Key，但请求频率不宜过高
2. **数据延迟**: 实时数据可能有 15 分钟延迟，与交易所数据源一致
3. **数据完整性**: 部分数据可能因交易所休市或数据源维护而暂时不可用
4. **用途定位**: 主要用于补充问财数据的不足，特别是技术指标和历史数据方面
5. **合规提醒**: 数据仅供学习研究使用，不构成投资建议

## 文件结构

```
akshare-data-fetcher/
├── SKILL.md                    # 本文件
├── scripts/
│   ├── fetch_fund_flow.py      # 资金流向
│   ├── fetch_technical_indicators.py  # 技术指标
│   ├── fetch_historical_data.py # 历史K线
│   ├── fetch_realtime_quote.py  # 实时行情
│   ├── validate_data.py        # 数据验证
│   └── monitor_data_quality.py # 数据质量监控
├── examples/
│   └── monitor_example.py      # 监控示例脚本
├── docs/
│   └── monitor_guide.md        # 监控使用指南
├── config/
│   └── monitor_config.json     # 监控配置文件
├── reports/                    # 监控报告目录
└── requirements.txt           # 依赖列表
```
