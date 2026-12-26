# Hướng dẫn vận hành — Văn phòng AI SolidCraft

## Cách dùng với Claude Desktop Free

1. Điền Gemini key vào biến `GEMINI_API_KEY` hoặc file `config\secrets.env` (không đưa key vào chat hay log).
2. Chạy `register-claude-desktop.ps1` trong PowerShell thường một lần. Script sẽ sao lưu cấu hình Claude Desktop cũ vào `_runtime\backups` và chỉ gộp MCP `ai-office-solidcraft`; JSON lỗi thì dừng không ghi.
3. Khởi động lại Claude Desktop. Chat tiếng Việt bình thường; Claude sẽ gọi tool `office_dispatch_job` với plan ngắn. Gọi `office_check_job` nếu job đang chạy; dùng `office_revise_job` để yêu cầu sửa; `office_open_in_solidcraft` mở thành phẩm.
4. Năm MCP tools: dispatch job, check job, list workers, revise job, open artifact. MCP stdout chỉ chứa JSON-RPC theo dòng; log nằm trong `logs`.

Runner dùng Python 3.15 stdlib, SolidCraft CLI DX12, Codex/Copilot theo cờ từ `docs\cli_help_dump.txt`, Gemini REST nếu có key, và Antigravity GUI qua hàng đợi. Không có Claude Code CLI dependency. Nếu chưa có Gemini key, L2 được ghi `skipped_no_gemini_key`; Claude Desktop có thể xem kết quả và ảnh để quyết định.

## Tình trạng khảo sát

SolidCraft CLI `0.68.0` ở `D:\veAI\solidcraft-cli.exe`; xem `docs/env_report.md`. Claude Code và Antigravity không được tìm thấy, nên ticket của chúng đi vào hàng đợi. Copilot CLI `1.0.129` và Codex CLI `0.180.0-alpha.5.1` hiện diện. Python launcher được liệt kê nhưng bị chặn/không chạy được trong phiên hiện tại; venv chưa tạo.

## Dùng trên máy có Python

```powershell
.\start-office.ps1
.\new-job.ps1 -Title 'Tấm gá 100x60x10' -Mode 3d -Worker codex
.\check-status.ps1
```

Với worker IDE, nộp manifest bằng `submit-task.ps1`. Ticket được giữ trong backlog; check-status hiển thị trạng thái.

## Quy trình một task

1. Chạy `.​start-office.ps1` trong PowerShell thường. Script dùng Python `D:\python314\python.exe`, đặt TEMP/TMP/cache trong runtime, và đặt Git safe.directory bằng biến môi trường của process.
2. Tạo ticket bằng `.​new-job.ps1 -Title 'Tấm gá 100x60x10' -Mode 3d -Worker codex -Request 'Yêu cầu đầy đủ...'`.
3. Worker chỉ sửa trong `designs\<task_id>`, tạo `.sc`, script, exports và nộp manifest bằng `.​submit-task.ps1`.
4. Orchestrator chạy L1 eval, bbox, body count, volume và kiểm tra cấu trúc export. L1 fail thì giao sửa trực tiếp, chưa gọi Boss. L1 pass mới chạy review L2 stateless.
5. Khi Boss ở file queue, xem `tasks\reviews\pending_boss\<task>.json` và ghi đúng JSON schema vào sibling `<task>.review.json`. Lần poll kế tiếp sẽ chốt PASS/REVISE/ESCALATE. Tối đa ba lượt.
6. Xem tiến độ bằng `.​check-status.ps1`. PASS chốt source, exports và `BAO_CAO.md` trong `tasks\done\<task_id>`; việc kẹt được đưa vào `tasks\escalated`.

## Kiểm thử E2E ngoài sandbox

Chạy lệnh duy nhất `.​run-verify.ps1`. Script kiểm tra version các CLI, compile module Python bằng Python 3.14, rồi chạy smoke thật. Để kiểm thử vòng điều phối mock Boss riêng, chạy `D:\python314\python.exe tests\smoke_test.py --mock-boss`.

Smoke test tạo biến thể lỗi 12 mm và biến thể chuẩn 10 mm, đo bbox/thể tích, dựng bốn lỗ xuyên Ø6, xuất STEP/STL/SVG và snapshot iso/top PNG. CLI crash được ghi kèm mã exit; file thiếu sẽ làm test thất bại thay vì bị báo PASS.

## Chế độ worker và export

SolidCraft native export schema đã khảo sát có STEP/STL và PNG snapshot; DXF/SVG/PDF không có trong schema này. SVG profile smoke được sinh từ kích thước đã biết. Worker/Claude chỉ chạy `auto_cli` khi `help_verified: true`; mặc định file_queue cho tới khi cờ noninteractive của đúng executable được xác minh. Antigravity mặc định IDE/file_queue. Không lưu credential và không sửa cấu hình global ở C:.

## Giới hạn kiểm thử hiện tại

CLI eval xác nhận volume/bbox. Trên máy này lệnh run/snapshot kết thúc native exception `0xC0000005`; STEP/STL được ghi ở một lần thử, còn `.sc` và PNG không được ghi. Vì thế chưa có nghiệm thu E2E hoàn chỉnh hoặc L2 Claude thật. MCP config có `--allow-path D:\AI-Office-SolidCraft`; nếu ứng dụng đang chạy MCP khác, cần khởi động lại server theo `.mcp.json`. Không cài package Python global.
