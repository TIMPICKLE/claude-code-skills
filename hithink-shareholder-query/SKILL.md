---
name: hithink-shareholder-query
description: 查询个股前十大股东、实际控制人、股权质押、股东人数变化等股本股东数据，支持自然语言问句输入。当用户询问前十大股东、实控人、股权质押、股东人数、股本变动等股东数据查询问题时，必须使用此技能。
---

# 问财股东股本查询

## 版本

`1.0.0`

## 调用方式

所有 API 调用统一通过 `iwencai.sh` 包装器：

```bash
bash ~/.claude/skills/iwencai-query/scripts/iwencai.sh hithink-shareholder-query 1.0.0 "<查询语句>"
```

数据来源：**同花顺问财**（https://www.iwencai.com/unifiedwap/chat）
