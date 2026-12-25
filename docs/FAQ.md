# 常见问题 / FAQ — PersonaClone

## 简体中文

### Q：需要准备哪些环境变量？

复制 `.env.example` 为 `.env`，按其注释填写 LLM 接口、OneBot 接口、会话标识等。仓库不包含任何真实值，缺少必填项时脚本会给出提示。

### Q：为什么打开面板显示缺少状态文件？

面板默认读取 `data/shadow_state.json`；首次运行尚未生成状态时会返回错误提示，这属于正常现象，启动一次守护进程或创建占位状态后即可。

### Q：端口 8099 或单实例锁被占用怎么办？

设置环境变量 `PERSONA_PANEL_PORT=18099` 与 `PERSONA_PANEL_LOCK_PORT=47893` 后再启动 `draft_panel.py`；默认端口保持不变以免影响既有实例。

### Q：`auto` 模式会直接发消息吗？

会，由 `shadow_runner.py` 通过你配置的 OneBot 接口发送。因此默认只推荐 `draft` 模式，启用 `auto` 前请先评估账号、平台规则与对方同意。

### Q：可以把仓库里的示例换成自己的数据吗？

可以。直接编辑 `profile/` 中的 Markdown / JSONL 与 `data/corpus/messages.jsonl`；请确保你有权使用这些数据，并且不要把真实数据提交回仓库。

### Q：为什么 `persona_editor.pyw --selftest` 失败？

请确认当前 Python 带 Tkinter 且仓库文件完整；`--selftest` 只读卡片，不需要显示器。若仍失败，请附上报错与 Python 版本。

## English

### Q: Which environment variables do I need?

Copy `.env.example` to `.env` and fill in the LLM endpoint, OneBot endpoint and session identifiers as documented inline. No real values are bundled; scripts report missing required fields.

### Q: Why does the panel report a missing state file?

The panel reads `data/shadow_state.json` by default. A fresh checkout has no state yet, so an error message is expected; run the runner once or create a placeholder state file.

### Q: Port 8099 or the single-instance lock is already in use. What now?

Set `PERSONA_PANEL_PORT=18099` and `PERSONA_PANEL_LOCK_PORT=47893` before launching `draft_panel.py`. Defaults stay unchanged so existing instances are not disturbed.

### Q: Does `auto` mode send messages directly?

Yes — `shadow_runner.py` sends through your configured OneBot endpoint. `draft` mode is therefore the recommended default; assess account, platform-rule and consent risks before enabling `auto`.

### Q: Can I replace the sample data with my own?

Yes. Edit the Markdown / JSONL files under `profile/` and `data/corpus/messages.jsonl`. Make sure you are allowed to use the data and never commit real data back to the repository.

### Q: Why does `persona_editor.pyw --selftest` fail?

Ensure your Python includes Tkinter and the repository is complete. `--selftest` only reads cards and needs no display; if it still fails, attach the traceback and Python version.
