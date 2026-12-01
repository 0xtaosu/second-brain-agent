# 系统架构

[English](architecture.md) | **简体中文**

Second Brain Agent 按四个解耦层级设计，使它成为一个可持续演进的 **AI Agent**，而不是一套静态笔记模板。

## 1. 记忆层（你的本地笔记库）

- 纯 Markdown 文件始终是唯一事实底座。
- `sb-agent init` 不要求你迁移现有笔记库，也不强依赖重型 Obsidian 插件。
- `schemas/` 中的最小化结构模板仅用于让 Agent 在创建全新日记、周报或项目页时有统一骨架；若目标库已有同名模板，默认原样保留。

## 2. 协议层（`protocol/`）

- `AGENTS.md`：面向主流 Agent 客户端的系统级行为规范。
- `WORKSPACE-SPEC.md`：目录职责边界、任务数据流（`Inbox → Next → Today → Daily`）与双链引用规范。
- `SKILL-INDEX.md`：按意图路由到具体 Skill 的总索引，并明确人机协同边界。

## 3. 能力层（`skills/` + `addons/*/skills/`）

- `.agents/skills/` 是**唯一真源**。
- 各客户端目录（`.claude/skills/`、`.codex/skills/`）仅保存相对路径软链，由 `sb-agent sync-skills` 或 `scripts/sync-skills.sh` 幂等维护。
- 每个 Skill 保持职责聚焦、边界清晰，按需衔接而不堆砌成巨型单体 Prompt。

## 4. 确定性运行时与自动化层（`src/` + `addons/*/scripts/`）

凡涉及并发安全、精确 Diff 或事件触发的能力，均由零第三方依赖的 Python 3.9+ 标准库实现：
- `second_brain_agent.cli`：非破坏式初始化、插件管理、软链同步、Git Hook 安装与 `doctor` 体检。
- `second_brain_agent.secrets`：分层安全密钥解析（环境变量 → 严格 `0600` 权限文件 → macOS Keychain）。
- `daily_hero_message.py`：非阻塞 `post-commit` 反思引擎，内置文件锁、防抖、顾问互盲、截断保护与写前重读。
- `sync_inspect.py`：只读双向 Diff 规划器，外置清单/日历/关键词配置，零污染同步标记。
