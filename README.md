# Claude Code Skills Collection

Claude Code 技能集合，包含金融数据查询、分析和自动化工具。

## 📦 技能列表

### 金融数据查询 (Hithink 系列)

| 技能 ID | 用途 |
|---------|------|
| hithink-astock-selector | A股股票筛选（行情、技术、财务、行业） |
| hithink-hkstock-selector | 港股股票筛选 |
| hithink-usstock-selector | 美股股票筛选 |
| hithink-etf-selector | ETF基金筛选 |
| hithink-cb-selector | 可转债筛选 |
| hithink-market-query | 实时行情查询（股价、涨跌、成交量） |
| hithink-finance-query | 财务数据查询（财报、利润、资产负债） |
| hithink-basicinfo-query | 基本资料查询（上市日期、行业、概念） |
| hithink-fund-selector | 公募基金筛选 |
| hithink-sector-selector | 板块筛选（行业、概念、地域） |
| hithink-index-query | 指数数据查询 |
| hithink-shareholder-query | 股东信息查询 |
| hithink-report-search | 研报搜索 |
| hithink-institution-query | 机构调研查询 |
| hithink-chain-analysis | 产业链分析 |
| hithink-announcement-search | 公告搜索 |
| hithink-macro-query | 宏观经济数据 |
| hithink-business-query | 主营业务/经营范围查询 |
| hithink-event-query | 事件驱动查询 |
| hithink-futures-query | 期货数据查询 |

### 数据获取工具

| 技能 | 用途 |
|------|------|
| iwencai-query | 问财查询包装器（统一调用所有 hithink 技能） |
| akshare-data-fetcher | AKShare 金融数据获取（资金流向、技术指标、K线） |
| news-search | 财经资讯搜索 |

### 分析工具

| 技能 | 用途 |
|------|------|
| financial-analyst | 美股深度分析（14+数据源） |
| claude-trading-skills | 量化交易技能集合 |
| csv-data-summarizer | CSV数据分析可视化 |

### 自动化工具

| 技能 | 用途 |
|------|------|
| pdf | PDF处理（读取/合并/拆分/OCR） |
| api2pdf-automation | HTML转PDF |
| cc-connect-manage | CC Connect管理 |
| memory-manager | 记忆管理 |
| academic-research-skills | 学术研究辅助 |

## 🚀 使用方式

### 问财查询（Hithink 技能）

```bash
# 统一通过 iwencai.sh 包装器调用
bash ~/.claude/skills/iwencai-query/scripts/iwencai.sh <skill-id> 1.0.0 "<查询>"

# 示例：查询股价
bash ~/.claude/skills/iwencai-query/scripts/iwencai.sh hithink-market-query 1.0.0 "联影医疗688271最新价格"

# 示例：选股
bash ~/.claude/skills/iwencai-query/scripts/iwencai.sh hithink-astock-selector 1.0.0 "市盈率低于20的半导体股票"
```

### AKShare 数据获取

```bash
# 资金流向
python ~/.claude/skills/akshare-data-fetcher/scripts/fetch_moneyflow.py --stock 688271 --type individual

# 技术指标
python ~/.claude/skills/akshare-data-fetcher/scripts/fetch_technical.py --stock 688271 --indicators macd,kdj,rsi

# 历史 K 线
python ~/.claude/skills/akshare-data-fetcher/scripts/fetch_kline.py --stock 688271 --period daily --start 2024-01-01
```

## 📊 数据源选择策略

| 场景 | 推荐数据源 | 原因 |
|------|-----------|------|
| 股票筛选/选股 | 问财 | 自然语言查询，支持复杂条件组合 |
| 基本面数据 | 问财 | 财务报表、股东信息、主营业务等更全面 |
| 资金流向 | AKShare | 问财数据有限，AKShare 提供主力/北向/板块资金详情 |
| 技术指标 | AKShare | MACD/KDJ/RSI 等计算更灵活，支持自定义参数 |
| 历史 K 线 | AKShare | 支持日/周/月线，可导出 CSV 进行本地分析 |
| 研报/公告 | 问财 | AKShare 不提供此类数据 |
| 宏观数据 | 问财 | AKShare 宏观数据接口有限 |

## 🔧 安装

### 通过 SkillHub CLI 安装

```bash
# 搜索技能
skillhub search "<关键词>"

# 安装技能
skillhub install <slug>

# 升级已安装技能
skillhub upgrade
```

### 手动安装

1. 克隆本仓库
2. 将需要的技能目录复制到 `~/.claude/skills/`
3. 根据各技能的 `SKILL.md` 配置依赖和环境变量

## ⚙️ 配置

### 环境变量

- `IWENCAI_API_KEY`: 问财 API 密钥（hithink 技能必需）
- `NEWS_API_KEY`: 新闻搜索 API 密钥（news-search 技能可选）

### 依赖安装

```bash
# AKShare 数据获取器
pip install -r ~/.claude/skills/akshare-data-fetcher/requirements.txt

# 新闻搜索
pip install -r ~/.claude/skills/news-search/scripts/requirements.txt
```

## 📝 许可证

各技能可能有不同的许可证，请查看各技能目录下的 `LICENSE.txt` 文件。

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

## 📧 联系方式

- GitHub: [TIMPICKLE](https://github.com/TIMPICKLE)
