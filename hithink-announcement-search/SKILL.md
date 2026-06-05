---
name: hithink-announcement-search
description: 搜索全市场（A股/港股）公司公告，包括定期报告、重大合同、资产重组、分红送转、停复牌等各类公告。当用户询问公司公告、年报季报、重大事项、分红方案等公告信息时，必须使用此技能。
---

# 问财公告搜索

## 版本

`1.0.0`

## 调用方式

所有 API 调用统一通过 `iwencai.sh` 包装器：

```bash
bash ~/.claude/skills/iwencai-query/scripts/iwencai.sh hithink-announcement-search 1.0.0 "<查询语句>"
```

数据来源：**同花顺问财**（https://www.iwencai.com/unifiedwap/chat）
