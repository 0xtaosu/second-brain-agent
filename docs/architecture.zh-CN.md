# 系统架构

[English](architecture.md) | **简体中文**

Second Brain Agent 按四个解耦层级设计，可无损融入你现有的 Markdown 笔记库与 AI Agent 客户端，而不是一个静态的 Obsidian 模板。

## 1. 记忆层（你的本地笔记库）

- 纯 Markdown 文件始终是唯一事实底座。
- `sb-agent init` 采用非破坏式挂载（绝不覆盖已有 `ToDo/*.md` 或 `AGENTS.md`）。
- 内置在 `src/second_brain_agent/assets/schemas/` 的最小化结构模板仅在目标库缺失对应文件时补齐。

## 2. 协议层（`assets/protocol/`）

- `AGENTS.md`：供宿主 Agent 客户端读取的工作区操作协议。
- `WORKSPACE-SPEC.md`：目录职责边界、任务数据流（`Inbox → Next → Today → Daily`）与双链引用规范。
- `SKILL-INDEX.md`：按意图路由到具体 Skill 的总索引与人机协同确认边界。

## 3. 能力层（`assets/skills/` + `assets/addons/*/skills/`）

- `.agents/skills/` 是**唯一真源**。
- 客户端目录（`.claude/skills/`、`.codex/skills/` 或自定义 `--harnesses`）仅保存经校验的相对软链，由 `sb-agent sync-skills` 维护。

## 4. 确定性工具与自动化层（`src/second_brain_agent/` + `assets/addons/*/scripts/`）

凡涉及并发控制、路径安全、精确 Diff 或事件触发的能力，均由零第三方依赖的 Python 3.9+ 标准库实现：
- `second_brain_agent.cli`：基于 `importlib.resources` 读取包内资源，执行严格库内路径边界校验、目标库 `.gitignore` 注入、`git rev-parse --git-path hooks` 钩子安装与 `doctor` 体检。
- `second_brain_agent.sb_secret_store`：不遮蔽标准库 `secrets` 的分层安全密钥解析（环境变量 → 单 fd 校验的 `0600` 文件 → macOS Keychain）。
- `daily_hero_message.py`：按提交范围触发的反思引擎，支持按库隔离锁、按域名隔离密钥、自定义栏目互盲过滤、输出净化、纯离线 `--dry-run` 与原子临时文件替换。
- `sync_inspect.py`：只读双向 Diff 规划器，具备 Apple 失败降级阻断（退出码 `3`）、跨日期安全去重、未配置日历标题脱敏与严格 Markdown/日期/时间校验。
