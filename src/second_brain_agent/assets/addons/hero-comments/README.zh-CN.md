# 插件：`hero-comments`

[English](README.md) | **简体中文**

由 `git commit`（`--commit HEAD`）异步触发的多视角日记反思引擎（顾问互不可见），并附带对话内多视角会诊 Skill（`sb-advisor-council`）。

## 启用

```bash
sb-agent addon enable hero-comments --vault /path/to/your/vault
sb-agent install-hook --vault /path/to/your/vault
```

## 配置

1. 编辑笔记库中的 `.second-brain/advisors.json`，自定义顾问角色、关注问题、`@` 召唤别名以及自动留言的顾问列表。
2. 通过环境变量（`SB_LLM_API_KEY`；或按域名自动匹配的 `OPENAI_API_KEY` / `DEEPSEEK_API_KEY`）或 `chmod 600` 权限文件 `~/.config/second-brain-agent/secrets.env` 提供 OpenAI 兼容接口密钥：
   ```bash
   SB_LLM_API_KEY=sk-...
   ```
   如需使用自定义端点或模型，可设置 `SB_LLM_API_URL`（外部地址要求 HTTPS）与 `SB_LLM_MODEL`。
3. **可选扩展**：把你自己编写或从开源社区安装的人物视角 Skill 放入 `.agents/skills/<skill-name>/`，并在 `.second-brain/advisors.json` 中将对应顾问的 `"skill"` 指向该目录名即可生效。

## 预览与演练

```bash
# 纯离线预览（零网络请求，检查目标文件、端点与发送字符数）
python3 /path/to/your/vault/.agents/scripts/daily_hero_message.py \
  --vault /path/to/your/vault \
  --advisor systems \
  --dry-run

# 实际调用模型并打印结果，但不写回日记
python3 /path/to/your/vault/.agents/scripts/daily_hero_message.py \
  --vault /path/to/your/vault \
  --advisor systems \
  --generate-only
```
