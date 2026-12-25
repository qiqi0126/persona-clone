# 测试与验证 / Testing & Verification — PersonaClone

## 简体中文

发布前完成以下隔离验证（详见 [docs/TESTING.md](docs/TESTING.md)）：

| 检查 | 结果 |
| --- | --- |
| `python -m compileall -q app` | ✅ 通过，0 语法错误 |
| `reply_engine` / `draft_cli` / `shadow_runner` 导入与逻辑自检 | ✅ `load_all`、`build_system`、`retrieve_context` 均返回预期合成数据 |
| `python app/persona_editor.pyw --selftest` | ✅ 退出码 0，成功读取 2 份示例卡片 |
| 隔离端口启动 `draft_panel.py`（`PERSONA_PANEL_PORT=18099`） | ✅ `/` 返回面板页面，`/api/state` 返回 HTTP 200 JSON |
| 编写期未调用真实 LLM / OneBot | ⏸ 需用户自备接口，不在仓库内提供 |

### 测试边界

发布前测试在隔离临时副本与独立端口（18099 / 47893）上进行，未连接真实 LLM、OneBot 或聊天平台，也不会修改用户正在运行的实例；`tests/smoke_test.py` 只验证本地加载、检索、面板页面模板与评测函数，不发起网络请求。

### 复现命令

```bash
python -m pip install -r requirements.txt
python -m compileall -q app
python tests/smoke_test.py
```

## English

The following isolated checks were completed before release (see [docs/TESTING.md](docs/TESTING.md)):

| Check | Result |
| --- | --- |
| `python -m compileall -q app` | ✅ Passed, 0 syntax errors |
| Import & logic check for `reply_engine` / `draft_cli` / `shadow_runner` | ✅ `load_all`, `build_system`, `retrieve_context` returned the synthetic data as expected |
| `python app/persona_editor.pyw --selftest` | ✅ Exit code 0, read 2 sample cards |
| `draft_panel.py` on an isolated port (`PERSONA_PANEL_PORT=18099`) | ✅ `/` served the panel HTML, `/api/state` returned HTTP 200 JSON |
| Real LLM / OneBot calls during publication checks | ⏸ Requires your own endpoint; not bundled |

### Test boundary

Pre-release tests ran in an isolated temporary copy on alternate ports (18099 / 47893), without connecting to real LLM, OneBot or chat platforms and without touching any running instance. `tests/smoke_test.py` only checks local loading, retrieval, the panel page template and evaluator helpers; it makes no network requests.

### Reproduce

```bash
python -m pip install -r requirements.txt
python -m compileall -q app
python tests/smoke_test.py
```
