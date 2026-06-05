# 数据质量监控使用指南

## 概述

`monitor_data_quality.py` 脚本用于定期监控 AKShare 数据的质量，包括以下检查项：

1. **数据完整性** - 检查必需字段是否存在且非空
2. **数据时效性** - 检查数据是否在有效期内
3. **数据准确性** - 检查数值是否在合理范围内
4. **异常值检测** - 检测超出正常范围的异常值

## 使用方法

### 1. 单次监控

```bash
# 监控单只股票
python scripts/monitor_data_quality.py 300227

# 监控多只股票
python scripts/monitor_data_quality.py 300227 688271 600519

# 指定数据类型
python scripts/monitor_data_quality.py 300227 --types realtime historical

# 输出JSON格式
python scripts/monitor_data_quality.py 300227 --format json

# 保存报告到文件
python scripts/monitor_data_quality.py 300227 --save
```

### 2. 定时监控

```bash
# 每30分钟监控一次
python scripts/monitor_data_quality.py 300227 --schedule 30

# 每60分钟监控多只股票
python scripts/monitor_data_quality.py 300227 688271 --schedule 60
```

定时监控会持续运行，直到手动停止（Ctrl+C）。

### 3. 使用配置文件

创建配置文件 `config/monitor_config.json`：

```json
{
  "stock_codes": ["300227", "688271", "600519"],
  "data_types": ["realtime", "historical"],
  "schedule_interval_minutes": 30
}
```

然后使用配置文件运行：

```bash
python scripts/monitor_data_quality.py --config config/monitor_config.json
```

## 报告说明

### 评分标准

- **90-100分**: 优秀 - 数据质量很好
- **80-89分**: 良好 - 数据质量较好
- **60-79分**: 一般 - 数据质量一般，需要关注
- **0-59分**: 较差 - 数据质量差，需要处理

### 检查项说明

#### 1. 数据完整性
检查必需字段是否存在且非空。不同数据类型的必需字段不同：

- **实时行情**: 最新价、涨跌幅、成交量、成交额、市盈率、市净率
- **历史K线**: 开盘、收盘、最高、最低、成交量、涨跌幅
- **资金流向**: 主力净流入、超大单净流入、大单净流入
- **技术指标**: MA5、MA10、MA20

#### 2. 数据时效性
检查数据是否在有效期内：

- **实时行情**: 5分钟内有效
- **历史K线**: 1天内有效
- **资金流向**: 30分钟内有效
- **技术指标**: 1小时内有效

#### 3. 数据准确性
检查数值是否在合理范围内：

- 价格 > 0
- 涨跌幅在 -11% 到 11% 之间（A股涨跌停限制）
- 成交量 >= 0

#### 4. 异常值检测
检测超出正常范围的异常值：

- 涨跌幅: -11% ~ 11%
- 市盈率: -1000 ~ 10000
- 市净率: 0 ~ 1000
- 换手率: 0 ~ 100%

## 报告输出

报告会保存到以下目录：

```
~/.claude/skills/akshare-data-fetcher/reports/
```

文件名格式：`data_quality_report_YYYYMMDD_HHMMSS.{format}`

支持的输出格式：
- `text` - 文本格式（默认）
- `json` - JSON格式
- `html` - HTML格式

## 定时任务配置

### Windows 任务计划程序

1. 打开"任务计划程序"
2. 创建基本任务
3. 设置触发器（如每天、每小时等）
4. 设置操作：
   - 程序: `python`
   - 参数: `C:\Users\Administrator\.claude\skills\akshare-data-fetcher\scripts\monitor_data_quality.py 300227 --save`
   - 起始于: `C:\Users\Administrator\.claude\skills\akshare-data-fetcher`

### Linux/Mac Cron

```bash
# 编辑crontab
crontab -e

# 添加定时任务（每30分钟执行一次）
*/30 * * * * cd /path/to/akshare-data-fetcher && python scripts/monitor_data_quality.py 300227 --save
```

## 故障排除

### 1. 网络连接问题

如果出现网络错误，检查：
- 网络连接是否正常
- 代理设置是否正确
- 防火墙是否阻止访问

### 2. 数据获取失败

如果数据获取失败，可能原因：
- 股票代码错误
- 数据源维护中
- 请求频率过高

### 3. 报告保存失败

检查：
- 目录权限
- 磁盘空间
- 文件名是否包含特殊字符

## 最佳实践

1. **定期监控**: 建议每天至少执行一次数据质量监控
2. **多股票监控**: 同时监控多只股票可以更全面地了解数据质量
3. **保存报告**: 使用 `--save` 参数保存报告，便于后续分析
4. **设置告警**: 当评分低于阈值时，及时处理问题
5. **记录问题**: 将发现的问题记录下来，便于追踪和改进
