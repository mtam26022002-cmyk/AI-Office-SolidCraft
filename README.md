# AI-Office-SolidCraft

Automated multi-agent CAD pipeline for SolidCraft CLI 0.68.0 with MCP integration for Claude Desktop and Codex workers.

## Prerequisites
- Windows 10/11
- Python 3.11+
- SolidCraft CLI 0.68.0 (`solidcraft-cli.exe`)
- Claude Desktop and Codex CLI

## Quick Setup
1. Clone or download this repository:
   ```powershell
   git clone [https://github.com/](https://github.com/)<YOUR_USERNAME>/AI-Office-SolidCraft.git
   cd AI-Office-SolidCraft
   ```
2. Install Python dependencies (if any):
   ```powershell
   pip install -r requirements.txt
   ```
3. Create your local config from the template:
   ```powershell
   Copy-Item config\office_config.example.json config\office_config.json
   ```
   Edit `config/office_config.json` to set your local paths (`solidcraft_cli`, Python executable, and any required API keys).
4. Configure Claude Desktop MCP (`claude_desktop_config.json`):
   - Standard install: `%APPDATA%\Claude\claude_desktop_config.json`
   - Microsoft Store (MSIX) install: `%LOCALAPPDATA%\Packages\Claude_*\LocalCache\Roaming\Claude\claude_desktop_config.json`
   - Register `ai-office-solidcraft` and add `"--allow-path", "<path-to-repo>"` to the `solidcraft` MCP server `args`.
   - Fully quit and reopen Claude Desktop.

## Notes for Windows Users
- GPU crash workaround (0xC0000005): when running `solidcraft-cli.exe` directly in PowerShell with sketches/extrusions, set:
  ```powershell
  $env:WGPU_BACKEND="dx12"
  $env:WGPU_ADAPTER_NAME="Microsoft Basic Render Driver"
  ```
  (Handled automatically inside `office/cad_bridge.py`.)
- CAD Cookbook: verified gear tooth profiles (`sketch.line` + `solid.extrude`), multi-body bore ordering, and `body_name` conventions are in `docs/solidcraft_cad_cookbook.md`.

## Path Customization (New Machine)
After cloning, copy `config/office_config.example.json` to `config/office_config.json` and `config/secrets.env.example` to `config/secrets.env`, then update any machine-specific paths (`D:\veAI\...` or `C:\Users\h2pc\...`) in:
- `.mcp.json` and `.vscode/mcp.json`
- `start-office.ps1` and `office/register_claude_desktop.py`
- `office/cad_verify.py` (fallback CLI path) and `office/mcp_office_server.py` (fallback GUI path)
- `CLAUDE.md` (note: keep the `REAL PATHS` header format aligned with `office/worker_adapters.py` if you rely on it)
