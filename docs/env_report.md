# Báo cáo môi trường

| Công cụ | Kết quả khảo sát |
|---|---|
| SolidCraft | `D:\veAI\solidcraft.exe` 0.68.0; CLI `D:\veAI\solidcraft-cli.exe` 0.68.0 |
| Claude Boss | Claude Desktop Free host via local stdio MCP; Claude Code CLI is not required |
| Codex | `C:\Users\h2pc\AppData\Local\OpenAI\Codex\bin\d4f3af0af09861c7\codex.exe`, 0.115.0; noninteractive flags are read from `docs/cli_help_dump.txt` |
| Copilot | `C:\Users\h2pc\AppData\Local\GitHubCopilotCLI\copilot.exe`, 1.0.21-0; flags from saved help dump |
| Antigravity | `C:\Users\h2pc\AppData\Local\Programs\antigravity\Antigravity.exe`, GUI/file queue |
| Python | `C:\Users\h2pc\AppData\Local\Python\bin\python.exe`, 3.15.3; stdlib only |
| Git | `D:\code=app\Git\cmd\git.exe`, 2.56.1.windows.1. `git init` tạo repo; status báo dubious ownership. Không sửa cấu hình global trên C: |
| uv / graphify | Không tìm thấy |

Ổ D còn 42,473,377,792 byte. CLI help xác nhận `mcp --headless --allow-path --compact --param-check strict`, `--render-gpu`, cùng run/eval/snapshot/render. `file.export` native liệt kê STEP/STL/JSON và không có DXF/SVG/PDF. Có thể dùng SVG biên dạng sinh riêng.

SolidCraft `eval` chạy thành công trên JSON script: 1 body, bbox 100×60×10 mm, volume 58,869.0266447 mm³. Trường hợp thickness 12 mm đo 70,869.0266447 mm³ và Z max 12 mm, nên sai lệch được phát hiện. Trên phiên này `run --save` và `snapshot` thoát bằng `0xC0000005` sau xử lý; STEP/STL có được ghi trong lần chạy đó nhưng `.sc` và PNG không. Chưa thể gọi là smoke E2E PASS.

Mọi file do tác vụ tạo nằm trong `D:\AI-Office-SolidCraft`. Đường dẫn cài đặt Codex/Copilot/Python và các binary SolidCraft vốn có nằm ngoài workspace; không ghi cấu hình vào các đường dẫn đó.

## Cập nhật theo xác nhận người dùng ngoài sandbox

Người dùng xác nhận Python 3.15.3 tại `C:\Users\h2pc\AppData\Local\Python\bin\python.exe`; runtime uses standard library only and scripts direct TEMP/TMP/PYTHONPYCACHEPREFIX into the project. Đường dẫn CLI h2pc: Codex `C:\Users\h2pc\AppData\Local\OpenAI\Codex\bin\d4f3af0af09861c7\codex.exe`; Copilot `C:\Users\h2pc\AppData\Local\GitHubCopilotCLI\copilot.exe`; Antigravity GUI `C:\Users\h2pc\AppData\Local\Programs\antigravity\Antigravity.exe`. Claude Desktop Free is the MCP host; no Claude Code CLI is required.

Các đường dẫn này là xác nhận người dùng, không phải kiểm tra thực thi trong phiên sandbox. Lần thử `exec_command` hiện dừng trước khi tạo process bằng `helper_unknown_error: setup refresh had errors`; do đó Claude/Copilot/Antigravity `--help`, Python `py_compile` và smoke test chưa chạy lại được. Worker chỉ được phép dùng `auto_cli` nếu mục cấu hình có `help_verified: true`; mặc định file_queue cho đến khi help được xác minh. Không có cấu hình global trên ổ C được sửa.

## Xác nhận CLI gần nhất của người dùng

Theo lần nghiệm thu PowerShell thường mới nhất: Python 3.14.2, SolidCraft CLI 0.68.0, Claude Code 2.1.79, Codex CLI 0.115.0, GitHub Copilot CLI 1.0.21-0, Antigravity 1.21.9. Codex/Copilot/Claude help được người dùng lưu ở `docs\cli_help_dump.txt`. CLI paths h2pc: Codex `C:\Users\h2pc\AppData\Local\OpenAI\Codex\bin\d4f3af0af09861c7\codex.exe`; Copilot `C:\Users\h2pc\AppData\Local\GitHubCopilotCLI\copilot.exe`. Claude/Antigravity được phân giải qua PATH nếu mục REAL PATHS không thể đọc. Lần kiểm tra mới nhất trong sandbox hiện vẫn bị process-helper chặn nên chưa thể đối chiếu nội dung dump này.
## Kiến trúc hiện tại

Boss là Claude Desktop Free qua `office/mcp_office_server.py` (stdio JSON-RPC), không dùng Claude Code CLI. Runtime là Python 3.15.3 stdlib từ `C:\Users\h2pc\AppData\Local\Python\bin\python.exe`. Gemini API dùng REST/urllib và chỉ báo key có/không; Antigravity là GUI/file_queue. Codex/Copilot flags được lấy từ `docs\cli_help_dump.txt` khi server khởi động. SolidCraft commands chạy với `WGPU_BACKEND=dx12`, fallback một lần `WGPU_ADAPTER_NAME=Microsoft Basic Render Driver` khi GPU crash. Registration script được tạo nhưng chưa chạy; file Claude Desktop C chỉ được sửa khi người dùng chủ động chạy script.
