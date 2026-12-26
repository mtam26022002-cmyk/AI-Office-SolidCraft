# SolidCraft AI Office — Boss map

## Current architecture

Claude Desktop Free is the interactive Boss and connects through the local `office/mcp_office_server.py` stdio server registered by `register-claude-desktop.ps1`. The project does not require Claude Code CLI. The server exposes exactly five tools: dispatch, check, list workers, revise, and open artifact. Gemini REST provides optional worker generation and image L2 review; without a key, L2 is explicitly marked skipped.

Project root: `D:\AI-Office-SolidCraft`. Read `BOSS_RULES.md` for assignment, 3-layer QA, review JSON and retry rules; read `AGENTS.md` before editing any design. Environment paths and verification limits: `docs/env_report.md` and `.json`.

Backlog tickets are JSON in `tasks/backlog`; each ticket owns `designs/<task_id>`. Workers submit manifests to `tasks/submissions/<worker>/<task_id>.json`. L1 verifier is `office/cad_verify.py`. L2 review is `office/worker_adapters.py`; pending manual Boss reviews are `tasks/reviews/pending_boss`. Orchestrator is `office/orchestrator.py` and polls independently. Final artifacts and Vietnamese report go under `tasks/done/<task_id>`; unresolved tasks go to `tasks/escalated`.

SolidCraft: `D:\veAI\solidcraft-cli.exe` 0.68.0; project MCP is headless/compact. Python 3.15.3: `C:\Users\h2pc\AppData\Local\Python\bin\python.exe`, standard library only. Runtime temp/cache/log output stays below this project. Codex/Copilot flags are read from `docs\cli_help_dump.txt`; Antigravity GUI stays file_queue. Start Claude Desktop with the registered local MCP server; registration is opt-in via `register-claude-desktop.ps1`.
