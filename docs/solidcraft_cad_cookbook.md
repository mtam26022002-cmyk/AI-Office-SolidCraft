# SolidCraft 0.68.0 — cookbook ngắn

Chỉ dùng các lệnh dưới đây trong JSON `{"commands":[{"command":"...","params":{...}}]}`. Mẫu `designs/smoke-test/plate.json` đã chạy qua `solidcraft-cli run` và `eval`: `solid.box` tạo phôi, `solid.cylinder` với `operation:"cut"` tạo lỗ tròn xuyên; đơn vị mm.

## Mẫu đã chạy: plate và 4 lỗ xuyên

```json
{
  "commands": [
    {"command":"solid.box","params":{"length":100,"width":60,"height":10,"name":"Mounting plate"}},
    {"command":"solid.cylinder","params":{"diameter":6,"height":10,"base":[10,10,0],"operation":"cut","name":"Through hole 1"}},
    {"command":"solid.cylinder","params":{"diameter":6,"height":10,"base":[90,10,0],"operation":"cut","name":"Through hole 2"}},
    {"command":"solid.cylinder","params":{"diameter":6,"height":10,"base":[10,50,0],"operation":"cut","name":"Through hole 3"}},
    {"command":"solid.cylinder","params":{"diameter":6,"height":10,"base":[90,50,0],"operation":"cut","name":"Through hole 4"}}
  ]
}
```

SolidCraft CLI chạy script bằng `run <model.json> --save <part.sc> --out <part.step> --out <part.stl> --param-check strict`. `eval <part.sc>` đo body count, bbox và volume. PNG dùng `snapshot --in <part.sc> --out <view.png> --view iso|top --no-grid --no-axes`.

## Quy tắc hình học an toàn

- Phôi hộp chữ nhật: `solid.box` với `length`, `width`, `height`; Z là chiều dày.
- Lỗ tròn xuyên: cylinder cắt đặt `base:[x,y,z_min]`, `height` bằng hoặc lớn hơn chiều dày, `operation:"cut"`. Đặt tên feature rõ ràng; nếu schema `solid.cylinder` trong command index của bản đang chạy yêu cầu `targets`, dùng đúng tên body được tạo và kiểm tra bằng `eval`.
- Với lỗ/vùng tròn, không tạo sketch rỗng rồi extrude cut. Dùng cylinder cut đã kiểm chứng ở trên. Chỉ dùng sketch/rectangle/fillet khi script được sinh theo schema lệnh đã kiểm tra trong `solidcraft_commands_index.json`; không tự đoán tên tham số.
- Xuất 2D: CLI native schema đã được kiểm tra hỗ trợ STEP/STL/JSON và PNG snapshot; không giả định DXF/PDF/SVG là native export. Nếu ticket yêu cầu SVG, worker phải tạo SVG hợp lệ trong design folder và L1 parse file.

## Lỗi thường gặp

`Wire has no closed loop` nghĩa là profile sketch dùng cho extrude/cut không tạo thành chu trình kín. Sửa bằng cách đóng điểm cuối về điểm đầu, bảo đảm không có đoạn hở/chồng sai, hoặc thay lỗ tròn bằng mẫu cylinder `operation:"cut"` ở trên. Không lặp lại feature `hole_cut` dựa trên một wire chưa được kiểm tra.

Nếu boolean nhắm sai body hoặc CLI cảnh báo resolve tên: dùng body name thực tế từ `eval`; không dùng tên hiển thị đoán như `plate` khi body thực tế là `Body1`. Sau mỗi boolean, eval phải vẫn có body count mong muốn và volume giảm đúng lượng vật liệu.

---
## VERIFIED GEAR & MULTI-BODY RECIPE (SOLIDCRAFT 0.68.0)

1. NEVER replace a toothed gear with a plain solid.cylinder. Build closed trapezoidal gear profiles with sketch.create + sketch.line ("closed": true) + solid.extrude.
2. Generate 4*Z CCW points via Python (tooth center/tip at 0 deg; ra=da/2, rf=df/2, step=2*pi/Z, th=k*step):
   (rf, th-0.32*step) -> (ra, th-0.14*step) -> (ra, th+0.14*step) -> (rf, th+0.32*step).
3. Safe multi-body order for shaft + hollow gears:
   - Create and bore ALL hollow gears/collars/spacers/bearings FIRST ("operation": "new_body", then full-length bore "operation": "cut" covering any collar/groove Z span) BEFORE creating the central shaft MS_01.
   - Then create central shaft MS_01 ("operation": "new_body") and join integral gears ("operation": "join").
4. Verified SolidCraft 0.68.0 command sequence:
   sketch.create {"plane":"XY","offset":20,"name":"Sk22"}
   sketch.line {"points":[[x0,y0],...],"closed":true}
   sketch.finish {}
   solid.extrude {"distance":10,"operation":"new_body","name":"MS_02"}
   solid.cylinder {"diameter":17.0,"height":12.0,"base":[0,0,19.0],"operation":"cut","name":"MS_02_Bore"}
5. Self-testing in PowerShell: call office.cad_bridge.run_script (or use its software-adapter env fallback) instead of raw solidcraft-cli.exe to avoid Windows DX12 0xC0000005 crashes. Verify timeline_errors=0, exact body names MS_01..MS_07, faces >= 2*Z per gear, and 0 interference.
6. Body naming rule (VERIFIED): Set "body_name": "MS_02" directly on solid.extrude / solid.cylinder when creating a new_body.
7. PowerShell GPU crash fix (VERIFIED): Before running solidcraft-cli.exe directly in PowerShell, set `$env:WGPU_BACKEND="dx12"; $env:WGPU_ADAPTER_NAME="Microsoft Basic Render Driver"` so sketch.line / solid.extrude never crash with 0xC0000005.
