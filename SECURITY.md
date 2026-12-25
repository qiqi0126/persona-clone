# Security Policy · 安全策略

## 支持范围 / Supported versions

| 版本 / Version | 支持 / Supported |
| --- | --- |
| 1.0.0（最新 / latest） | ✅ |
| 更早版本 / Older versions | ❌ |

## 安全模型 / Security model

PersonaClone 默认以草稿模式运行，面板仅绑定 `127.0.0.1`；所有密钥与接口地址通过环境变量 / `.env` 提供，仓库仅含合成占位数据。敏感话题触发 `handoff: true`，不会自动生成回复。`auto` 模式会向外部平台发送消息，启用前需自行评估账号、对象同意与平台规则风险。

PersonaClone runs draft-first by default with its panel bound to `127.0.0.1`. All keys and endpoints come from environment variables / `.env`, and the repository contains synthetic placeholders only. Sensitive topics trigger `handoff: true` and are not auto-answered. `auto` mode sends messages to external platforms; assess account, consent and platform-rule risks before enabling it.

## 报告漏洞 / Reporting a vulnerability

请使用 GitHub 的私密漏洞报告渠道（Security → Report a vulnerability），不要为安全问题开公开 Issue，也不要在 Issue 中粘贴真实凭据、主机地址、个人路径或私有数据。

Please use GitHub private vulnerability reporting (Security → Report a vulnerability). Do not open a public issue for security problems and never paste real credentials, host addresses, personal paths or private data into an issue.

请尽量包含：受影响版本、复现步骤、影响范围、最小化脱敏后的证据，以及你希望的修复方向。

Include the affected version, reproduction steps, impact, minimized redacted evidence and any suggested fix.

## 不在范围内的内容 / Out of scope

- 需要已失陷的本机、管理员权限或恶意第三方组件才能触发的场景 / Scenarios that require an already-compromised machine, admin access or malicious third-party components
- 社会工程、物理访问或第三方软件自身漏洞 / Social engineering, physical access or vulnerabilities in third-party software
- 未按 README 提示配置或未备份导致的误操作 / Misuse caused by ignoring README guidance or skipping backups
