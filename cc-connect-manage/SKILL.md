---
name: cc-connect-manage
description: 管理 cc-connect 服务（微信连接 Claude Code 的桥梁）。包括进程管理、多微信配置、故障排查。当用户提到 cc-connect、微信机器人、重启服务、绑定微信等操作时使用此技能。
---

# cc-connect 管理技能

## 概述

cc-connect 是将本地 AI 编程助手（Claude Code、Cursor、Gemini CLI）桥接到消息平台（微信、飞书、钉钉、Slack 等）的工具。

## 环境信息

- **安装路径**: `C:\Users\Administrator\AppData\Roaming\npm\node_modules\cc-connect`
- **配置文件**: `~/.cc-connect/config.toml`
- **会话数据**: `~/.cc-connect/sessions/`
- **微信数据**: `~/.cc-connect/weixin/`
- **PM2 日志**: `~/.pm2/logs/cc-connect-out.log`
- **版本**: 1.3.2

## 进程管理（PM2）

**cc-connect 由 PM2 守护进程管理**，切勿直接用 `Stop-Process` 或 `kill` 操作，否则会自动重启并可能产生重复实例。

| 操作 | 命令 |
|------|------|
| 查看状态 | `npx pm2 list` |
| 重启 | `npx pm2 restart cc-connect` |
| 停止 | `npx pm2 stop cc-connect` |
| 启动 | `npx pm2 start cc-connect` |
| 查看日志 | `npx pm2 logs cc-connect` |
| 最近N行日志 | `npx pm2 logs cc-connect --lines 50 --nostream` |
| 清除日志 | `npx pm2 flush cc-connect` |

### 常见陷阱

**绝对不要**直接在终端运行 `cc-connect` 命令启动新实例！这会导致 PM2 管理的实例 + 手动启动的实例同时运行，同一条微信消息被处理两次，用户收到重复回复。

## 配置文件结构

配置文件路径: `~/.cc-connect/config.toml`

### 单微信配置

```toml
language = "zh"

[log]
level = "info"

[[projects]]
name = "default"

[projects.agent]
type = "claudecode"

[projects.agent.options]
work_dir = "C:\\Users\\Administrator"
mode = "default"
# 可选模式: "default", "acceptEdits"(alias: "edit"), "plan", "auto", "bypassPermissions"(alias: "yolo")

[[projects.platforms]]
type = "weixin"

[projects.platforms.options]
token = "<account_id>:<secret_token>"
base_url = "https://ilinkai.weixin.qq.com"
account_id = "<account_id>"
```

### 多微信独立配置（推荐）

每个微信放在独立的 `[[projects]]` 中，互不干扰：

```toml
language = "zh"

[log]
level = "info"

[[projects]]
name = "weixin-1"

[projects.agent]
type = "claudecode"

[projects.agent.options]
work_dir = "C:\\Users\\Administrator"
mode = "default"

[[projects.platforms]]
type = "weixin"

[projects.platforms.options]
token = "<bot1_account_id>:<bot1_token>"
base_url = "https://ilinkai.weixin.qq.com"
account_id = "<bot1_account_id>"

[[projects]]
name = "weixin-2"

[projects.agent]
type = "claudecode"

[projects.agent.options]
work_dir = "C:\\Users\\Administrator\\Desktop\\ProjectB"
mode = "default"

[[projects.platforms]]
type = "weixin"

[projects.platforms.options]
token = "<bot2_account_id>:<bot2_token>"
base_url = "https://ilinkai.weixin.qq.com"
account_id = "<bot2_account_id>"
```

### 配置说明

- 每个 `[[projects]]` 有独立的 agent 和 platforms
- 不同 project 的对话上下文完全隔离
- 可为不同 project 设置不同的 `work_dir` 和 `mode`
- 修改配置后需 `npx pm2 restart cc-connect` 生效

## 绑定新微信

```bash
cc-connect weixin setup
```

扫码绑定后会自动写入 config.toml。

**注意**: `weixin setup` 会**覆盖**现有平台配置，不是追加。如需保留多个微信：
1. 先备份现有 config.toml
2. 运行 `cc-connect weixin setup` 获取新 token
3. 手动编辑 config.toml，将新旧 token 分别放入不同的 `[[projects]]`
4. `npx pm2 restart cc-connect`

## 故障排查

### 消息重复回复

**原因**: 多个 cc-connect 实例同时运行

**排查**:
```powershell
Get-Process -Name "cc-connect" | Select-Object Id, StartTime
```

**修复**: 如果有多个进程，说明手动启动了额外实例：
```powershell
# 杀掉所有实例
Get-Process -Name "cc-connect" | Stop-Process -Force
# 等 PM2 重启（只会启动一个）
Start-Sleep -Seconds 5
npx pm2 list
```

### 发送失败 ret=-2

**原因**: context_token 失效或未建立

**解决**:
1. 从微信端给机器人发一条消息以重新建立 context_token
2. 如仍失败，重新绑定：`cc-connect weixin setup`
3. 绑定后 `npx pm2 restart cc-connect`

### Microsoft Store 弹出

**原因**: Windows 的 App Execution Aliases 中 `python.exe` / `python3.exe` 是 Microsoft Store 的快捷方式

**解决**:
```powershell
Remove-Item "$env:LOCALAPPDATA\Microsoft\WindowsApps\python.exe" -Force -ErrorAction SilentlyContinue
Remove-Item "$env:LOCALAPPDATA\Microsoft\WindowsApps\python3.exe" -Force -ErrorAction SilentlyContinue
```

或在 **设置 → 应用 → 应用执行别名** 中关闭 python.exe 和 python3.exe。

### allow_from 警告

日志中 `allow_from is not set — all users are permitted` 表示任何人都可以给机器人发消息并触发 Claude Code。如需限制：

```toml
[[projects.platforms]]
type = "weixin"

[projects.platforms.options]
token = "..."
base_url = "https://ilinkai.weixin.qq.com"
account_id = "..."
allow_from = ["user1@im.wechat", "user2@im.wechat"]
```

### admin_from 警告

`admin_from is not set` 表示 `/shell`、`/restart` 等管理命令被禁用。如需启用：

```toml
[projects.platforms.options]
# ...
admin_from = ["your_wechat_id@im.wechat"]
```

## 查看当前配置

```powershell
Get-Content "$env:USERPROFILE\.cc-connect\config.toml" -Raw
```

## 文档

- GitHub: https://github.com/chenhg5/cc-connect
