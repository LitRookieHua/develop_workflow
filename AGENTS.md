# develop_workflow — Antigravity (AGY) 规则入口

@[CLAUDE.md](CLAUDE.md)

## Antigravity (AGY) 环境映射

> 本文件仅作 AGY 入口桥接；所有工作流规范与硬规则的**唯一权威源**仍为 [CLAUDE.md](CLAUDE.md) 及 `.claude/references/`。

- **工具名等价映射**（`.claude/skills/` 与 `.claude/references/` 中沿用 Claude Code 术语）：
  - `TaskCreate` / 任务清单 → 使用 `update_steps`
  - `AskUserQuestion` → 使用 `ask_question`
  - `Bash` → 使用 `run_command`
- **Windows Shell 差异**：AGY 默认终端为 `pwsh`（PowerShell），执行手册中 Bash 写法（如 `$'...\n...'`、heredoc、`curl --data-binary`）时按 PowerShell 等价语法执行，或显式调用 Git Bash。
- **飞书通知与联系人查询**：直接使用当前环境已加载的 `lark-im` / `lark-contact` skills。
- **TRACE32 在线调试**：若当前 AGY 环境未配置 `imo-plugin-t32-toolkit` / `t32-kb` MCP，可直接使用 `tools/Trace32Debug/` 下的 Python 脚本。
