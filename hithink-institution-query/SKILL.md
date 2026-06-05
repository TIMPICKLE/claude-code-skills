---
name: hithink-institution-query
description: 查询机构对个股的研究评级、业绩预测、目标价、ESG评级、券商金股等数据，支持自然语言问句输入。当用户询问机构评级、盈利预测、目标价、券商金股、分析师推荐等机构研究数据时，必须使用此技能。
---

# 问财机构研究与评级查询

## 版本

`1.0.0`

## 调用方式

所有 API 调用统一通过 `iwencai.sh` 包装器：

```bash
bash ~/.claude/skills/iwencai-query/scripts/iwencai.sh hithink-institution-query 1.0.0 "<查询语句>"
```

数据来源：**同花顺问财**（https://www.iwencai.com/unifiedwap/chat）
