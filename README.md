# PersonaClone · 文字风格分身 / Local Text Style Persona Engine

<p align="center">
  <img src="https://cdn.jsdelivr.net/gh/qiqi0126/persona-clone@main/assets/icon.png" alt="PersonaClone icon" width="180" height="180">
</p>

<p align="center">
  <strong>本地语料检索 + 风格卡 + 对象画像 + 记忆，生成自然候选回复；默认只起草，不自动发送。</strong><br>
  <strong>Local corpus retrieval, style cards, counterpart profiles and memories to draft natural replies — draft-first, never auto-send by default.</strong>
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-2563EB.svg"></a>
  <a href="CHANGELOG.md"><img alt="Version: v1.0.0" src="https://img.shields.io/badge/version-v1.0.0-7C3AED.svg"></a>
  <a href="docs/ARCHITECTURE.md"><img alt="Platform: Windows / Cross-platform" src="https://img.shields.io/badge/platform-Windows%20%2F%20Cross--platform-0078D6.svg"></a>
  <a href="docs/ARCHITECTURE.md"><img alt="Runtime: Python 3.10+" src="https://img.shields.io/badge/runtime-Python%203.10%2B-5391FE.svg"></a>
  <a href="docs/ARCHITECTURE.md"><img alt="Stack: Local LLM + OneBot" src="https://img.shields.io/badge/stack-Local%20LLM%20%2B%20OneBot-512BD4.svg"></a>
  <a href="#文档索引"><img alt="Docs: Bilingual 中/EN" src="https://img.shields.io/badge/docs-Bilingual%20%E4%B8%AD%2FEN-10B981.svg"></a>
</p>

<p align="center">
  <a href="#简体中文">简体中文</a> · <a href="#english">English</a> · <a href="docs/ARCHITECTURE.md">架构 ARCHITECTURE.md</a> · <a href="docs/FAQ.md">常见问题 FAQ</a>
</p>

---

## 简体中文

### 项目简介

**PersonaClone（文字风格分身）** 是一套本地优先的文字风格模拟与回复草拟工具：从历史聊天语料中检索相似表达，结合风格卡、对象画像、近期状态与长期记忆，生成贴近指定说话风格的候选回复。它默认运行在**草稿模式**——在本地面板里给出候选，由使用者自行决定是否发送；同时提供 CLI、评测脚本、卡片编辑器和可选的 OneBot 守护进程。

仓库只包含程序与**合成占位数据**（合成消息、示例风格卡与画像），不包含任何真实聊天记录、账号或密钥。

### 核心特性

- **本地语料检索**：`reply_engine.py` 用字符 n-gram 相似度从 `data/corpus/messages.jsonl` 检索相近会话，结合记忆、对象画像与状态片段构建提示词，无需向量数据库。
- **风格卡与对象画像**：`profile/style_card.md`、`friend_profile.md`、`latest_state.md`、`memories.jsonl` 全部为可编辑文本；`persona_editor.pyw` 提供 Tkinter 图形编辑器与 `--selftest`。
- **本地草稿面板**：`draft_panel.py` 默认仅监听 `127.0.0.1:8099`，支持暂停 / 接管状态，只展示候选回复；端口可用 `PERSONA_PANEL_PORT` 覆盖，单实例锁可用 `PERSONA_PANEL_LOCK_PORT` 覆盖。
- **CLI 草稿与评测**：`draft_cli.py` 从命令行或上下文文件生成草稿；`evaluate.py` 在留出集上评估风格相似度与回复差异。
- **可选守护进程**：`shadow_runner.py` 支持 `draft`（只记录）与 `auto` 模式，内置人工接管检测、安静时段、频率限制与主动开场；敏感话题强制 `handoff: true`。
- **零硬编码凭据**：LLM 地址、密钥、模型、OneBot 接口与会话 ID 全部通过 `.env` 或环境变量配置，`.env.example` 仅含占位值。

### 实测验证摘要

发布前完成以下隔离验证（详见 [docs/TESTING.md](docs/TESTING.md)）：

| 检查 | 结果 |
| --- | --- |
| `python -m compileall -q app` | ✅ 通过，0 语法错误 |
| `reply_engine` / `draft_cli` / `shadow_runner` 导入与逻辑自检 | ✅ `load_all`、`build_system`、`retrieve_context` 均返回预期合成数据 |
| `python app/persona_editor.pyw --selftest` | ✅ 退出码 0，成功读取 2 份示例卡片 |
| 隔离端口启动 `draft_panel.py`（`PERSONA_PANEL_PORT=18099`） | ✅ `/` 返回面板页面，`/api/state` 返回 HTTP 200 JSON |
| 编写期未调用真实 LLM / OneBot | ⏸ 需用户自备接口，不在仓库内提供 |

### 系统要求 / Requirements

- **操作系统**：Windows 10/11（`guard_persona.ps1` 与 `start_hidden.vbs` 仅 Windows）；Python 部分跨平台
- **Python**：3.10 或更高版本
- **依赖**：`pip install -r requirements.txt`（`requests`、`qrcode`）
- **可选**：Tkinter（`persona_editor.pyw`）、OneBot v11 兼容 HTTP 接口、OpenAI 兼容 LLM 接口

### 安装与启用

```bash
git clone https://github.com/qiqi0126/persona-clone.git
cd persona-clone
python -m pip install -r requirements.txt
cp .env.example .env      # Windows: copy .env.example .env
```

编辑 `.env` 填写你自己的 LLM 与 OneBot 配置；所有字段说明见 `.env.example` 内的注释。不要提交 `.env`、`logs/` 或 `data/` 中的个人运行数据。

需要使用图形编辑器时直接运行 `python app/persona_editor.pyw`；需要开机隐藏启动面板时可参考 `start_hidden.vbs`（仅 Windows，可自行调整路径）。

### 快速开始

1. 生成一条 CLI 草稿（无需启动面板）：

```bash
python app/draft_cli.py --n 30 --text "今天忙完了，晚点聊"
```

2. 启动本地草稿面板，浏览器打开 `http://127.0.0.1:8099/`：

```bash
python app/draft_panel.py
```

3. 只记录不发送地跑一次守护进程：

```bash
python app/shadow_runner.py --mode draft --once
```

4. 查看评测脚本用法并按需运行：

```bash
python app/evaluate.py --help
```

5. 需要自定义合成数据时，直接编辑 `profile/` 与 `data/corpus/messages.jsonl`，或使用图形编辑器保存。

### 命令速览

| 命令 | 作用 |
| --- | --- |
| `python app/draft_cli.py --n 30 --text "..."` | 终端生成候选回复草稿 |
| `python app/draft_panel.py` | 启动本地草稿面板（默认 `127.0.0.1:8099`，`PERSONA_PANEL_PORT` 可覆盖） |
| `python app/shadow_runner.py --mode draft --once` | 单次草稿模式运行守护逻辑 |
| `python app/shadow_runner.py --mode auto` | 自动模式（发送前请自行评估风险与平台规则） |
| `python app/evaluate.py --help` | 留出集评测入口 |
| `python app/persona_editor.pyw` | 打开风格卡 / 画像编辑器 |
| `python app/persona_editor.pyw --selftest` | 无 GUI 自检，验证卡片可读取 |
| `python app/make_login_qr.py` | 生成 OneBot 登录二维码（按文件内说明配置） |

### 架构总览

`reply_engine.py` 负责加载 `profile/` 与 `data/corpus/`、检索上下文并拼装提示词；`draft_cli.py` 与 `draft_panel.py` 复用同一引擎，后者仅提供本地 HTTP 面板与 API；`shadow_runner.py` 负责轮询 / 发送与安全分流；`persona_editor.pyw` 与 `evaluate.py` 是独立的编辑与评测前端。详细组件表与数据流见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

### 安全与可靠性

- 草稿面板只绑定 `127.0.0.1`；不要把端口暴露到公网或不可信局域网。
- 默认推荐 `draft` 模式；`auto` 模式可能向第三方平台自动发送内容，启用前请确认平台规则、对象同意与账号风险。
- 转账、健康、情感承诺、见面、道歉、身份询问等敏感场景由规则强制标记 `handoff: true`，不会自动回复。
- API 密钥只放在 `.env` 或进程环境变量；仓库与示例均使用占位值。
- 运行数据（`logs/`、`data/shadow_state.json`、真实语料）已被 `.gitignore` 覆盖，请勿提交。

### 目录结构

```text
persona-clone/
├── app/                  # 核心引擎、CLI、面板、守护、编辑器、评测脚本
├── data/
│   └── corpus/messages.jsonl   # 合成示例语料
├── profile/              # 合成风格卡、对象画像、状态、记忆
├── eval/ · logs/         # 预留目录（运行数据不提交）
├── tests/smoke_test.py   # 发布前自检脚本
├── docs/                 # 架构、测试、FAQ
├── assets/icon.png       # README 图标（jsDelivr 引用）
├── requirements.txt
├── .env.example
├── .gitignore
├── .github/workflows/ci.yml
├── LICENSE · SECURITY.md · CONTRIBUTING.md · CHANGELOG.md · AGENTS.md
└── README.md
```

### 文档索引

| 文档 | 内容 |
| --- | --- |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 模块职责、请求与检索数据流、安全边界 |
| [docs/TESTING.md](docs/TESTING.md) | 测试矩阵、发布前实际结果与测试边界 |
| [docs/FAQ.md](docs/FAQ.md) | 常见配置、运行与排障问题 |
| [CHANGELOG.md](CHANGELOG.md) | 版本变更记录 |
| [CONTRIBUTING.md](CONTRIBUTING.md) | 贡献流程与中英文档同步约定 |
| [SECURITY.md](SECURITY.md) | 安全模型与漏洞报告方式 |
| [AGENTS.md](AGENTS.md) | 面向 AI 编程代理的仓库约定 |

### 开发与测试

```bash
python -m pip install -r requirements.txt
python -m compileall -q app
python tests/smoke_test.py
python app/persona_editor.pyw --selftest
```

- `tests/smoke_test.py` 仅使用仓库内合成数据，不发起任何网络请求。
- 修改 `reply_engine.py` 或面板 API 后，请同步更新 `docs/TESTING.md` 中的测试说明。
- CI（`.github/workflows/ci.yml`）在 Ubuntu + Python 3.12 上执行编译检查、冒烟测试与文件清单检查。

### 已知限制与注意事项

- 仓库内的语料、风格卡与人物画像均为**合成占位内容**，不代表任何真实人物；请自行准备合法、获授权的数据。
- 回复质量取决于所选 LLM、提示词与语料；离线状态无法生成真实模型回复。
- OneBot 实现差异较大，`shadow_runner.py` 按常见 v11 HTTP 接口约定编写，接入前请对照你的实现调整并先跑 `draft` 模式。
- `guard_persona.ps1` 与 `start_hidden.vbs` 仅适用于 Windows；Linux/macOS 用户请直接运行 Python 脚本。
- 仓库不附带任何模型权重、不提供自动发送合规担保，也不对第三方平台封禁或内容后果负责。

### 贡献与反馈

欢迎提交 Issue 与 Pull Request。请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md) 与 [AGENTS.md](AGENTS.md)，保持中英文文档同步，并用脱敏占位数据复现问题。安全漏洞请走私密漏洞报告渠道，不要公开提交。

### 许可证

本项目采用 **MIT License** 开源，完整条款见 [LICENSE](LICENSE)。

### 免责声明

本项目仅用于文字风格研究与个人辅助草拟。使用者应自行确保数据来源合法、取得必要授权，并遵守目标平台规则与适用法律；因使用本工具产生的任何内容、账号或法律后果由使用者自行承担。

---

## English

### Overview

**PersonaClone** is a local-first text-style persona engine. It retrieves similar expressions from a chat corpus and combines a style card, counterpart profile, recent state and long-term memories to draft replies in a chosen voice. It is **draft-first** by default: a localhost panel proposes candidate replies for a human to review, while CLI tools, an evaluator, a card editor and an optional OneBot runner are included.

The repository ships **synthetic placeholder data only** (sample messages, style card and profile); it contains no real chat logs, accounts or keys.

### Key Features

- **Local corpus retrieval**: `reply_engine.py` uses character n-gram similarity over `data/corpus/messages.jsonl` to find related exchanges, then blends memories, counterpart profile and recent state into the prompt — no vector database required.
- **Style card & counterpart profile**: `profile/style_card.md`, `friend_profile.md`, `latest_state.md` and `memories.jsonl` are plain editable files; `persona_editor.pyw` provides a Tkinter editor with `--selftest`.
- **Localhost draft panel**: `draft_panel.py` binds `127.0.0.1:8099` by default with pause / takeover state and draft-only output; override the port with `PERSONA_PANEL_PORT` and the single-instance lock with `PERSONA_PANEL_LOCK_PORT`.
- **CLI drafting & evaluation**: `draft_cli.py` produces drafts from CLI arguments or a context file; `evaluate.py` compares style similarity and reply differences on a held-out set.
- **Optional runner**: `shadow_runner.py` supports `draft` (record only) and `auto` modes with manual-takeover detection, quiet hours, rate limits and proactive openers; sensitive topics force `handoff: true`.
- **No hardcoded credentials**: LLM URL, key, model, OneBot endpoint and session IDs are all supplied via `.env` or environment variables; `.env.example` holds placeholders only.

### Verified Test Summary

The following isolated checks were completed before release (see [docs/TESTING.md](docs/TESTING.md)):

| Check | Result |
| --- | --- |
| `python -m compileall -q app` | ✅ Passed, 0 syntax errors |
| Import & logic check for `reply_engine` / `draft_cli` / `shadow_runner` | ✅ `load_all`, `build_system`, `retrieve_context` returned the synthetic data as expected |
| `python app/persona_editor.pyw --selftest` | ✅ Exit code 0, read 2 sample cards |
| `draft_panel.py` on an isolated port (`PERSONA_PANEL_PORT=18099`) | ✅ `/` served the panel HTML, `/api/state` returned HTTP 200 JSON |
| Real LLM / OneBot calls during publication checks | ⏸ Requires your own endpoint; not bundled |

### 系统要求 / Requirements

- **OS**: Windows 10/11 for the `.ps1` guard and `.vbs` launcher; Python components are cross-platform
- **Python**: 3.10 or newer
- **Dependencies**: `pip install -r requirements.txt` (`requests`, `qrcode`)
- **Optional**: Tkinter (`persona_editor.pyw`), an OneBot v11-compatible HTTP endpoint, an OpenAI-compatible LLM endpoint

### Installation

```bash
git clone https://github.com/qiqi0126/persona-clone.git
cd persona-clone
python -m pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` with your own LLM and OneBot settings; every key is documented in `.env.example`. Never commit `.env`, `logs/` or personal runtime data under `data/`.

For the GUI editor run `python app/persona_editor.pyw`. On Windows, `start_hidden.vbs` is a minimal launcher template for starting the panel hidden; adjust paths as needed.

### Quick Start

1. Draft from the CLI (no panel needed):

```bash
python app/draft_cli.py --n 30 --text "Busy day today, talk later"
```

2. Start the localhost draft panel and open `http://127.0.0.1:8099/`:

```bash
python app/draft_panel.py
```

3. Run the runner once in record-only draft mode:

```bash
python app/shadow_runner.py --mode draft --once
```

4. Inspect the evaluator options:

```bash
python app/evaluate.py --help
```

5. Edit `profile/` and `data/corpus/messages.jsonl` directly, or use the GUI editor, to customize the synthetic data.

### Command Overview

| Command | Purpose |
| --- | --- |
| `python app/draft_cli.py --n 30 --text "..."` | Draft candidate replies in the terminal |
| `python app/draft_panel.py` | Start the localhost draft panel (`127.0.0.1:8099`; override with `PERSONA_PANEL_PORT`) |
| `python app/shadow_runner.py --mode draft --once` | Run one record-only draft cycle |
| `python app/shadow_runner.py --mode auto` | Auto mode (review platform rules and risks first) |
| `python app/evaluate.py --help` | Held-out evaluation entry point |
| `python app/persona_editor.pyw` | Open the style-card / profile editor |
| `python app/persona_editor.pyw --selftest` | Headless card readability self-test |
| `python app/make_login_qr.py` | Generate a OneBot login QR code (follow the file comments) |

### Architecture Overview

`reply_engine.py` loads `profile/` and `data/corpus/`, retrieves context and builds prompts. `draft_cli.py` and `draft_panel.py` reuse that engine, with the panel adding a localhost HTTP UI/API only. `shadow_runner.py` handles polling, sending and safety handoff; `persona_editor.pyw` and `evaluate.py` are independent editing and evaluation front ends. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the component table and data flow.

### Security & Reliability

- The draft panel binds `127.0.0.1` only; do not expose it to the public internet or untrusted LANs.
- `draft` mode is the recommended default. `auto` mode may send content to third-party platforms automatically — confirm platform rules, counterpart consent and account risk first.
- Transfers, health, emotional commitments, meeting up, apologies, identity questions and similar sensitive cases are forced to `handoff: true` and are not auto-answered.
- Keep API keys in `.env` or process environment variables only; the repository and examples use placeholders.
- Runtime data (`logs/`, `data/shadow_state.json`, real corpus files) is ignored by `.gitignore`; never commit it.

### Repository Layout

```text
persona-clone/
├── app/                  # Core engine, CLI, panel, runner, editor and evaluator
├── data/
│   └── corpus/messages.jsonl   # Synthetic sample corpus
├── profile/              # Synthetic style card, counterpart profile, state and memories
├── eval/ · logs/         # Reserved runtime directories (not committed with user data)
├── tests/smoke_test.py   # Pre-release self-check
├── docs/                 # Architecture, testing, FAQ
├── assets/icon.png       # README icon (served via jsDelivr)
├── requirements.txt
├── .env.example
├── .gitignore
├── .github/workflows/ci.yml
├── LICENSE · SECURITY.md · CONTRIBUTING.md · CHANGELOG.md · AGENTS.md
└── README.md
```

### Documentation Index

| Document | Contents |
| --- | --- |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Module responsibilities, retrieval/request flow and safety boundaries |
| [docs/TESTING.md](docs/TESTING.md) | Test matrix, pre-release results and limits |
| [docs/FAQ.md](docs/FAQ.md) | Common setup, runtime and troubleshooting questions |
| [CHANGELOG.md](CHANGELOG.md) | Release history |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Contribution workflow and bilingual sync rules |
| [SECURITY.md](SECURITY.md) | Security model and vulnerability reporting |
| [AGENTS.md](AGENTS.md) | Repository conventions for AI coding agents |

### Development & Testing

```bash
python -m pip install -r requirements.txt
python -m compileall -q app
python tests/smoke_test.py
python app/persona_editor.pyw --selftest
```

- `tests/smoke_test.py` uses bundled synthetic data only and makes no network calls.
- Update `docs/TESTING.md` when changing `reply_engine.py` or panel APIs.
- CI (`.github/workflows/ci.yml`) runs compile checks, smoke tests and a file inventory check on Ubuntu with Python 3.12.

### Known Limitations

- The bundled corpus, style card and persona profile are **synthetic placeholders**, not real people. Supply lawful, authorized data of your own.
- Draft quality depends on the selected LLM, prompt and corpus; no real model reply can be produced offline.
- OneBot implementations vary. `shadow_runner.py` follows the common v11 HTTP conventions — adjust it to your deployment and start with `draft` mode.
- `guard_persona.ps1` and `start_hidden.vbs` are Windows-only; Linux/macOS users should run the Python scripts directly.
- No model weights are bundled, no compliance guarantee for automated sending is made, and the project is not responsible for platform bans or content consequences.

### Contributing & Feedback

Issues and Pull Requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md) first, keep Chinese and English docs in sync, and use redacted placeholder data in reports. Report security issues privately, never in a public issue.

### License

This project is released under the **MIT License**. See [LICENSE](LICENSE) for the full text.

### Disclaimer

This project is intended for text-style research and personal drafting assistance only. Users are responsible for lawful data sources, necessary consent, platform rules and applicable laws; any content, account or legal consequences of use rest with the user.
