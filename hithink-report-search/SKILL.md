---
name: hithink-report-search
description: 搜索主流投研机构研究报告，支持按股票、行业、研究员等维度检索研报标题、评级、摘要。当用户询问研报、券商报告、机构研究、研报评级等投研报告相关问题时，必须使用此技能。
---

# 问财研报搜索

## 版本

`1.0.0`

## 调用方式

所有 API 调用统一通过 `iwencai.sh` 包装器：

```bash
bash ~/.claude/skills/iwencai-query/scripts/iwencai.sh hithink-report-search 1.0.0 "<查询语句>"
```

数据来源：**同花顺问财**（https://www.iwencai.com/unifiedwap/chat）
