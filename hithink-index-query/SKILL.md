---
name: hithink-index-query
description: 查询全球主要指数（上证指数、沪深300、创业板指、纳斯达克、标普500等）实时行情、涨跌幅、估值等数据，支持自然语言问句输入。当用户询问指数行情、指数涨跌幅、指数估值等指数数据查询问题时，必须使用此技能。
---

# 问财指数数据查询

## 版本

`1.0.0`

## 调用方式

所有 API 调用统一通过 `iwencai.sh` 包装器：

```bash
bash ~/.claude/skills/iwencai-query/scripts/iwencai.sh hithink-index-query 1.0.0 "<查询语句>"
```

数据来源：**同花顺问财**（https://www.iwencai.com/unifiedwap/chat）
