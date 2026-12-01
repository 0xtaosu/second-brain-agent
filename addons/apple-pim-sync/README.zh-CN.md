# 插件：`apple-pim-sync`

[English](README.md) | **简体中文**

面向 Markdown 第二大脑（`ToDo/Next.md`、`Life/Daily/YYYY-MM-DD.md`、`ToDo/Inbox.md`）与 macOS 提醒事项 / 日历的**零污染、授权先行**双向同步插件。

## 前置条件

- macOS
- 已在 `~/.agents/skills/apple-pim` 安装外部 `apple-pim` Skill（或通过环境变量 `APPLE_PIM_DIR` 指定路径）

## 启用

```bash
sb-agent addon enable apple-pim-sync --vault /path/to/your/vault
```

## 配置

编辑笔记库中的 `.second-brain/apple-pim-sync.json`，将其中的提醒事项清单名（`active_list` / `inbox_list`）、日历名称（`work` / `study` / `personal`）和分类关键词改成你自己的本机配置。

## 只读扫描测试

```bash
# 离线模式（仅扫描本地笔记库，不调用苹果端）
python3 /path/to/your/vault/.agents/scripts/sync_inspect.py --vault /path/to/your/vault --skip-apple

# 完整只读扫描（比对笔记库与 Apple Reminders / Calendar）
python3 /path/to/your/vault/.agents/scripts/sync_inspect.py --vault /path/to/your/vault
```
