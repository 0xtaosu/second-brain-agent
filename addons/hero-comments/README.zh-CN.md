# 插件：`hero-comments`

[English](README.md) | **简体中文**

由 `git commit` 异步触发的多视角日记反思引擎（顾问互不可见），并附带对话内多视角会诊 Skill（`sb-advisor-council`）。

## 启用

```bash
sb-agent addon enable hero-comments --vault /path/to/your/vault
sb-agent install-hook --vault /path/to/your/vault
```

## 配置

1. 编辑笔记库中的 `.second-brain/advisors.json`，自定义顾问角色、关注问题、`@` 召唤别名以及自动留言的顾问列表。
2. 通过环境变量（`SB_LLM_API_KEY` / `OPENAI_API_KEY` / `DEEPSEEK_API_KEY`）或 `chmod 600` 权限文件 `~/.config/second-brain-agent/secrets.env` 提供 OpenAI 兼容接口密钥：
   ```bash
   SB_LLM_API_KEY=sk-...
   ```
   如需使用自定义端点或模型，可设置 `SB_LLM_API_URL` 与 `SB_LLM_MODEL`。
3. **可选扩展**：把你自己编写或从开源社区安装的人物视角 Skill 放入 `.agents/skills/<skill-name>/`，并在 `.second-brain/advisors.json` 中将对应顾问的 `"skill"` 指向该目录名即可生效。（为尊重上游开源协议并保持灵活性，本仓库不直接打包第三方人物 Skill 源码。）

## 演练测试（不写入日记）

```bash
python3 /path/to/your/vault/.agents/scripts/daily_hero_message.py \
  --vault /path/to/your/vault \
  --advisor systems \
  --dry-run
```
