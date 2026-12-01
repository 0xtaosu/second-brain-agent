# Second Brain Agent

[English](README.md) | **简体中文**

**一个本地优先、跨客户端（Harness-Agnostic）、人机协同的「第二大脑 AI Agent」，可无损挂载到任意 Markdown / Obsidian 知识库。**

> **这不是又一个 Obsidian 模板。**  
> 市面上大多数“第二大脑”仓库要求你抛弃原有笔记，去克隆一套塞满脆弱插件的空文件夹模板。**Second Brain Agent** 是一个可安装的 AI Agent 运行时（CLI + 操作协议 + 组合式 Skills + 确定性 Python 工具 + Git Hook 自动化），它可以**非破坏式地挂载到你现有的 Markdown / Obsidian 笔记库**，并原生兼容 Claude Code、Codex、Antigravity、Cursor、OpenClaw 等主流 Agent 客户端。

---

## 为什么需要它？

直接把通用编程 Agent 接到个人笔记库上，通常会踩三个坑：
1. **静默越权**：AI 替你编造反思、擅自重排日程，或者往日记里堆满机器同步 ID 和大段 HTML 注释。
2. **客户端割裂**：同一套提示词和脚本在 `.claude/`、`.codex/` 和本地别名之间来回复制，越维护越乱。
3. **让大模型干确定性的脏活**：让 LLM 手动比对日历差异、做文件锁和防抖，既费 Token 又容易漂移。

**Second Brain Agent** 通过四项核心设计解决这些问题：
- **人机协同契约（Human-in-the-Loop）**：所有决策类工作流（`sb-today-todo`、`sb-gtd`、`sb-weekly-review`、`sb-apple-pim-sync`）强制执行「**只读梳理 → 提出草案 → 本人确认 → 增量落盘**」两步循环；而纯记录类操作（如 `sb-memos`）保持一步速记。
- **多客户端单一真源**：所有 Skills 统一维护在 `.agents/skills/`，通过 `sb-agent sync-skills` 自动软链到 `.claude/skills/`、`.codex/skills/` 等目录，改一处全端生效。
- **确定性脚本 + 大模型判断分工**：解析、Diff 比对、去重、文件锁、防抖与 Hook 触发由零依赖 Python 3.9+ 标准库脚本完成；LLM 只专注理解、提炼与建议。
- **本地优先、零污染记忆**：纯 Markdown 文件始终是你的记忆底层。同步指纹只存在外部元数据（如 Apple 提醒事项备注）中，绝不污染日记正文。

---

## 系统架构

```mermaid
flowchart LR
    U["用户 / Agent 客户端 (Claude Code · Codex · Antigravity · OpenClaw)"]
    P["协议层 (AGENTS.md · SKILL-INDEX.md · 人机协同契约)"]
    S["核心 Skills (.agents/skills/sb-*)"]
    A["可选插件 Addons (hero-comments · apple-pim-sync)"]
    T["确定性工具 (CLI · sync_inspect.py · daily_hero_message.py)"]
    V["你的本地 Markdown / Obsidian 笔记库 (File-as-Memory)"]

    U --> P --> S --> V
    U --> A --> T --> V
    V -. "git post-commit" .-> T
```

详细设计见：[架构说明](docs/architecture.zh-CN.md) 与 [人机协同设计理念](docs/human-in-the-loop.zh-CN.md)。

---

## 3 条命令快速上手

运行环境要求：**Python 3.9+**（零第三方运行时依赖）。

```bash
# 1. 克隆并安装 CLI
git clone https://github.com/0xtaosu/second-brain-agent.git
cd second-brain-agent
pip install -e .

# 2. 将 Agent 挂载到现有（或新建）Markdown / Obsidian 笔记库
#    非破坏式安装：绝不覆盖你已有的任何笔记或模板
sb-agent init --vault /path/to/your/vault

# 3. 检查安装与运行健康状态
sb-agent doctor --vault /path/to/your/vault
```

> 不想 `pip install` 也可以直接用标准库运行：
> `PYTHONPATH=src python3 -m second_brain_agent.cli init --vault /path/to/your/vault`

---

## 核心 Agent Skills（跨平台、零外部依赖）

| Skill | 职责 | 执行模式 |
|---|---|---|
| `sb-memos` | 带时间戳的随手想法速记，追加到日记 `Memos` | 直接增量记录 |
| `sb-daily-review` | 按口述与事实整理当天日记各栏目，保留个人语气 | 增量整理 |
| `sb-weekly-review` | 汇总一周事实、生成反思与下周计划草案，经本人拍板后落盘 | **人机协同（先议后写）** |
| `sb-gtd` | 收集任务、分流 `Inbox`、维护 `Next`/`Waiting`/`Someday`/`Archive` | **人机协同（先议后写）** |
| `sb-today-todo` | 结合本周任务与可选日历冲突梳理今日候选，本人点选后再同步日记 | **人机协同（先议后写）** |
| `sb-area-board` | 按真实项目目录同步 Area 看板与项目元数据 | 增量整理 |
| `sb-metadata` | 为指定 Markdown 笔记补充/更新 `tags`、`description` 和日期元数据 | 增量整理 |

---

## 可选插件（Addons）

查看全部可用插件：

```bash
sb-agent addon list
```

### 1. `hero-comments` — Git 提交触发的多视角日记反思引擎
- 通过 `.git/hooks/post-commit` 在后台异步运行（与 `obsidian-git` 或普通 Git 无缝配合，不阻塞提交）。
- **顾问互不可见**：调用模型前自动剥离已有 `## 💬` 留言区和 `%%注释%%`，确保不同视角彼此独立、不互相附和。
- **自动触发 + `@` 按需召唤**：写完 `Review` 达到字数与防抖门槛后自动触发指定顾问；在日记任意处写 `@risk` 或 `@leverage` 即可按需召唤对应视角。
- **自带通用视角，支持自由扩展**：默认在 `.second-brain/advisors.json` 提供 Systems（系统原则）/ Leverage（杠杆长期）/ Risk（尾部风险）三个通用镜头，也支持在 `.agents/skills/` 中挂载你自建或开源社区的人物视角 Skill。

```bash
sb-agent addon enable hero-comments --vault /path/to/your/vault
sb-agent install-hook --vault /path/to/your/vault
```

详细配置见：[addons/hero-comments/README.zh-CN.md](addons/hero-comments/README.zh-CN.md)

### 2. `apple-pim-sync` — macOS 提醒事项与日历零污染双向同步
- **全集 vs 子集边界**：Apple 端承载生活 + 学习 + 工作全集；Markdown 笔记库专注工作 + 学习子集，生活习惯不回流污染任务库。
- **只读 Diff 规划器**：`sync_inspect.py` 只读扫描 `ToDo/Next.md`、当日日记 `To-Do`、`ToDo/Inbox.md` 以及 Apple 提醒事项和日历，输出完整变更计划，**必须经本人确认后才执行写入**。
- **配置完全外置**：清单名称、日历映射与领域分类关键词全部配置在 `.second-brain/apple-pim-sync.json`。

```bash
sb-agent addon enable apple-pim-sync --vault /path/to/your/vault
```

详细配置见：[addons/apple-pim-sync/README.zh-CN.md](addons/apple-pim-sync/README.zh-CN.md)

---

## CLI 命令速查

| 命令 | 说明 |
|---|---|
| `sb-agent init --vault <path>` | 非破坏式挂载协议、核心 Skills、最小 Schema 与多客户端软链 |
| `sb-agent sync-skills --vault <path>` | 幂等地将 `.agents/skills/*` 软链到 `.claude/skills/` 和 `.codex/skills/` |
| `sb-agent addon list` | 列出所有可选插件 |
| `sb-agent addon enable <name> --vault <path>` | 在指定笔记库启用插件并生成默认配置 |
| `sb-agent install-hook --vault <path>` | 安装/更新非阻塞的 `post-commit` Git 钩子（用于 `hero-comments`） |
| `sb-agent doctor --vault <path>` | 一键诊断 Python 版本、Skills、软链、插件配置与密钥可用性 |

---

## 安全与隐私设计

- **密钥绝不进 Git**：凭证按「环境变量 → `chmod 0600` `~/.config/second-brain-agent/secrets.env` → macOS Keychain」分层读取，密钥值永不写日志、永不出现在命令行参数中。
- **完全本地运行、零遥测**：所有操作只发生在你的本地 Markdown 文件和你自行配置的 OpenAI 兼容 API 之间。
- **个人配置彻底外置**：顾问角色配置、Apple 清单/日历映射与分类关键词均保存在本地 `.second-brain/*.json`（默认已被 `.gitignore` 忽略）。

---

## 开源协议

[MIT](LICENSE)
