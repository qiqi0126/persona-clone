# 架构总览 / Architecture Overview — PersonaClone

## 简体中文

### 组件职责

| 组件 | 职责 |
| --- | --- |
| `app/reply_engine.py` | 加载 `profile/` 与 `data/corpus/`，提供 `load_all`、`build_system`、`retrieve_context` 与候选生成逻辑 |
| `app/draft_cli.py` | 命令行草稿入口，读取引擎结果并打印候选回复 |
| `app/draft_panel.py` | 本地 HTTP 草稿面板与 `/api/state` 状态接口；默认 `127.0.0.1:8099`，支持 `PERSONA_PANEL_PORT`、`PERSONA_PANEL_LOCK_PORT` |
| `app/shadow_runner.py` | 可选 OneBot 守护：轮询、消息发送、安静时段、频率限制、人工接管与敏感话题 handoff |
| `app/persona_editor.pyw` | Tkinter 卡片编辑器，支持 `--selftest` |
| `app/evaluate.py` | 留出集风格评测 |
| `app/guard_persona.ps1` · `start_hidden.vbs` | Windows 进程保护 / 隐藏启动模板 |

### 数据流

1. 启动时读取 `profile/style_card.md`、`friend_profile.md`、`latest_state.md`、`memories.jsonl` 与合成语料 `data/corpus/messages.jsonl`。
2. 输入上下文后由 `retrieve_context` 按字符 n-gram 相似度召回相关片段。
3. `build_system` 合并风格、对象与记忆片段并生成系统提示；再由配置的 LLM 接口生成候选。
4. 草稿面板仅展示候选；守护进程在 `draft` 模式只记录，在 `auto` 模式通过 OneBot 接口发送，敏感话题先分流为 handoff。

### 安全边界

- 面板不监听非回环地址；不内置任何真实账号、群号、密钥或聊天记录。
- 仓库不包含自动绕过平台风控的逻辑；运行数据位于 `logs/`、`data/shadow_state.json` 等被忽略路径中。

## English

### Component responsibilities

| Component | Responsibility |
| --- | --- |
| `app/reply_engine.py` | Loads `profile/` and `data/corpus/`; exposes `load_all`, `build_system`, `retrieve_context` and draft generation |
| `app/draft_cli.py` | CLI entry point that prints candidate replies |
| `app/draft_panel.py` | Localhost HTTP draft panel and `/api/state`; defaults to `127.0.0.1:8099`, with `PERSONA_PANEL_PORT` / `PERSONA_PANEL_LOCK_PORT` overrides |
| `app/shadow_runner.py` | Optional OneBot runner: polling, sending, quiet hours, rate limits, takeover detection and sensitive-topic handoff |
| `app/persona_editor.pyw` | Tkinter card editor with `--selftest` |
| `app/evaluate.py` | Held-out style evaluation |
| `app/guard_persona.ps1` · `start_hidden.vbs` | Windows process watch / hidden-launch templates |

### Data flow

1. At startup, load `profile/style_card.md`, `friend_profile.md`, `latest_state.md`, `memories.jsonl` and the synthetic corpus `data/corpus/messages.jsonl`.
2. Given an input, `retrieve_context` recalls related fragments by character n-gram similarity.
3. `build_system` merges style, counterpart and memory fragments into the system prompt; the configured LLM endpoint drafts candidates.
4. The panel only displays candidates. The runner records in `draft` mode, sends through the OneBot endpoint in `auto` mode, and routes sensitive topics to handoff first.

### Security boundaries

- The panel never binds non-loopback addresses and bundles no real accounts, group IDs, keys or chat logs.
- No code attempts to bypass platform risk controls; runtime data lives under ignored paths such as `logs/` and `data/shadow_state.json`.
