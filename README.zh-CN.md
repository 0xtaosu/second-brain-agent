# Second Brain Agent

[English](README.md) | **简体中文**

**一个本地优先、人机协同的第二大脑工作流、确定性工具与自动化套件，面向已有 AI Agent 客户端（Claude Code / Codex / Antigravity / Cursor / OpenClaw）。**

> **这不是又一个 Obsidian 模板。**  
> 市面上大多数“第二大脑”仓库要求你抛弃原有笔记，去克隆一套塞满脆弱插件的空文件夹模板。**Second Brain Agent** 是一套可安装的 CLI + 行为协议 + 组合式 Skills + 确定性 Python 脚本与 Git Hook 套件，可**非破坏式地挂载到任意现有 Markdown / Obsidian 笔记库**，让你的主力 AI 客户端以有纪律的个人幕僚方式协作。

---

## 职责边界（代码保证 vs 宿主 Agent 执行）

| 层级 | 责任主体 | 具体保证 |
|---|---|---|
| **安装、软链与 Vault 边界保护** | Python CLI（`sb-agent`） | 非破坏式挂载（即便 `--force` 也绝不覆盖 `ToDo/*.md`）、严格库内路径校验、自动写入目标库 `.gitignore`、原子更新 manifest。 |
| **确定性 Diff 与提交后反思** | 独立 Python 脚本 | 零第三方依赖解析、按库隔离文件锁、纯离线 `--dry-run` 预览、按端点域名隔离 API Key、原子写回文件、Apple 读取失败时自动阻断误推。 |
| **对话路由、整理与审批闭环** | 遵循 `AGENTS.md` 与 `SKILL.md` 的宿主 Agent | 识别意图路由到对应 Skill，并执行「只读提案 → 本人确认 → 增量落盘」的人机协同流程。 |

---

## 系统架构

```mermaid
flowchart LR
    U["用户 + 宿主 Agent 客户端 (Claude Code · Codex · Antigravity · OpenClaw)"]
    P["协议层 (AGENTS.md · SKILL-INDEX.md · 人机协同契约)"]
    S["核心 Skills (.agents/skills/sb-*)"]
    A["可选插件 Addons (hero-comments · apple-pim-sync)"]
    T["确定性 Python 工具 (sb-agent · sync_inspect.py · daily_hero_message.py)"]
    V["你的本地 Markdown / Obsidian 笔记库 (File-as-Memory)"]

    U --> P --> S --> V
    U --> A --> T --> V
    V -. "git post-commit (--commit HEAD)" .-> T
```

详细设计见：[架构说明](docs/architecture.zh-CN.md) 与 [人机协同设计理念](docs/human-in-the-loop.zh-CN.md)。

---

## 3 条命令快速上手

运行环境要求：**Python 3.9+**（零第三方运行时依赖）。支持普通 `pip install .`（wheel/sdist）以及源码直跑。

```bash
# 1. 克隆并安装 CLI
git clone https://github.com/0xtaosu/second-brain-agent.git
cd second-brain-agent
pip install .

# 2. 将 Agent 套件挂载到现有（或新建）Markdown / Obsidian 笔记库
#    非破坏式安装：已有笔记、ToDo 清单和已有 AGENTS.md 均保持原样
sb-agent init --vault /path/to/your/vault

# 3. 体检安装状态、软链目标与目标库 .gitignore 保护
sb-agent doctor --vault /path/to/your/vault
```

> 不想 `pip install` 也可以直接用标准库运行：
> `PYTHONPATH=src python3 -m second_brain_agent.cli init --vault /path/to/your/vault`

---

## 支持矩阵

| 维度 | 默认支持 | 说明 |
|---|---|---|
| **客户端软链** | `.claude/skills/`、`.codex/skills/` | 可用 `--harnesses .claude,.codex,.cursor` 指定任意库内相对目录，并自动持久化到 `.second-brain/config.json`。 |
| **已有 `AGENTS.md`** | 原样保留 | 若库内已有自定义 `AGENTS.md`，可参考 `.second-brain/SKILL-INDEX.md` 按需引入。 |
| **日记目录布局** | `Life/Daily/YYYY-MM-DD.md` 与 `Life/Daily/YYYY/YYYY-MM-DD.md` | 核心 Skills 与两个插件均同时兼容平铺和按年份分目录两种布局。 |
| **操作系统** | macOS / Linux（完整），Windows（核心 CLI，需开启软链权限） | `apple-pim-sync` 插件仅限 macOS。 |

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

```bash
sb-agent addon list
```

### 1. `hero-comments` — 按提交范围触发的多视角日记反思引擎
- 通过 `.git/hooks/post-commit` 传入 `--commit HEAD` 后台异步运行，仅检查本次提交实际改动的日记。
- **顾问互不可见**：调用模型前自动剥离你配置的 `section_heading`（及旧版 `## 💬` 区块）和 `%%注释%%`，确保各视角独立发言。
- **离线预览与生成分离**：`--dry-run` 为 100% 离线预览（零网络请求）；`--generate-only` 调用模型打印结果但不写回日记。
- **自带通用视角，支持自由扩展**：默认在 `.second-brain/advisors.json` 提供 Systems（系统原则）/ Leverage（杠杆长期）/ Risk（尾部风险）三个通用镜头，并支持在 `.agents/skills/` 中挂载你自建或开源社区的人物视角 Skill。

```bash
sb-agent addon enable hero-comments --vault /path/to/your/vault
sb-agent install-hook --vault /path/to/your/vault
```

详细配置见：[hero-comments 中文说明](src/second_brain_agent/assets/addons/hero-comments/README.zh-CN.md)

### 2. `apple-pim-sync` — macOS 提醒事项与日历零污染双向同步
- **全集 vs 子集边界**：Apple 端承载生活 + 学习 + 工作全集；Markdown 笔记库专注工作 + 学习子集，生活习惯不回流污染任务库。
- **只读 Diff 与降级保护**：`sync_inspect.py` 严格只读；一旦某项 Apple 查询失败或疑似截断，自动阻断对应的新增提案并返回退出码 `3`，绝不把读取失败误当成“全部待新增”。
- **最小化隐私暴露**：未列入配置的私人日历默认只展示忙闲时段（不暴露标题，显式传 `--include-all-calendars` 才展开），所有外部标题渲染前均做换行折叠与转义。

```bash
sb-agent addon enable apple-pim-sync --vault /path/to/your/vault
```

详细配置见：[apple-pim-sync 中文说明](src/second_brain_agent/assets/addons/apple-pim-sync/README.zh-CN.md)

---

## CLI 命令速查

| 命令 | 说明 |
|---|---|
| `sb-agent init --vault <path>` | 非破坏式挂载协议、核心 Skills、最小 Schema、目标库 `.gitignore` 与客户端软链 |
| `sb-agent sync-skills --vault <path>` | 幂等地将 `.agents/skills/*` 软链到已配置的客户端目录 |
| `sb-agent addon list` | 列出所有可选插件 |
| `sb-agent addon enable <name> --vault <path>` | 在已初始化的笔记库启用插件并生成默认配置 |
| `sb-agent install-hook --vault <path>` | 通过 `git rev-parse --git-path hooks` 安装/更新非阻塞 `post-commit` 钩子 |
| `sb-agent doctor --vault <path>` | 一键诊断 Python、manifest、目标库 `.gitignore`、Skills、软链目标与插件健康状态 |

---

## 安全与隐私设计

- **自动保护目标 Vault 的 `.gitignore`**：`sb-agent init` 会自动向 `<vault>/.gitignore` 写入托管忽略块（忽略 `.second-brain/advisors.json`、`.second-brain/apple-pim-sync.json`、`.second-brain/*.local.json` 与 `.second-brain/logs/`），若检测到这些文件已被 Git 跟踪会主动告警。
- **密钥绝不进 Git、按端点域名隔离**：凭证通过独立的 `sb_secret_store.py`（不遮蔽 Python 标准库 `secrets`）按「环境变量 → 单 fd 校验的 `0600` `secrets.env` → macOS Keychain」分层读取；仅向对应官方域名使用对应供应商兜底 Key，拒绝外部非 HTTPS 端点。
- **完全本地运行、零遥测**：所有操作只发生在你的本地 Markdown 文件和你自行配置的 OpenAI 兼容接口之间。

---

## 开源协议

[MIT](LICENSE)
