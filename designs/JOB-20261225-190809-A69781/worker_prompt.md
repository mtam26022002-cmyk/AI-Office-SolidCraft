TASK JSON:
{
  "task_id": "JOB-20261225-190809-A69781",
  "title": "WAVE110-C1-MAINSHAFT. CHỈ làm việc và lưu mọi file trong D:\\AI-Office-SolidCraft",
  "owner": "codex",
  "preferred_owner": "codex",
  "mode": "assembly",
  "requested_mode": "assembly",
  "original_user_request": "WAVE110-C1-MAINSHAFT. CHỈ làm việc và lưu mọi file trong D:\\AI-Office-SolidCraft\\. SolidCraft 0.68.0, mm. Trục Z, Z=0 mặt trong ổ bi trái, tâm (0,0). Tạo 7 body riêng:\n- MS_01: trục Ø12 (Z=-10..0) / Ø17 (Z=0..128) liền bánh răng 13T (Z=6..16, m=2, d=26, da=30, df=21).\n- MS_02: bánh răng 22T (Z=20..30, d=44, da=48, df=39, lỗ Ø17) + cổ rãnh càng cua Ø30 x 4.5 phía Z+ (Z=30..34.5, rãnh đáy Ø26, rộng 3.2; khoét lỗ Ø17 thông suốt toàn bộ cả bánh răng lẫn cổ, không giao cắt MS_01).\n- MS_03: bánh răng 24T (Z=38..48, m_eff=2.043, d=49.04, da=53.04, df=44.04, lỗ Ø17) + 3 vấu chó cao 3 phía Z- (Z=35..38, phân bố đều 120°).\n- MS_04: bánh răng 18T (Z=52..62, d=36.78, da=40.78, df=31.78, lỗ Ø17, rãnh then 5x2).\n- MS_05: bạc ID17 OD24 Z=62..66.\n- MS_06: vòng bi 6201 12x32x10, Z=-10..0.\n- MS_07: vòng bi 6203 17x40x12, Z=66..78.\nYêu cầu bắt buộc:\n- Tuân thủ đúng mục VERIFIED GEAR & MULTI-BODY RECIPE trong docs\\solidcraft_cad_cookbook.md: đỉnh 1 răng tại góc 0°, faces >= 2*Z trên MS_01..MS_04, đặt đúng body_name MS_01..MS_07, không giao cắt.\n- Xuất đủ bộ model.* và mainshaft.* (.sc, .step, .stl, .svg và PNG iso/front/top).",
  "plan_pending": false,
  "specs": {
    "units": "mm",
    "expected_body_count": 7,
    "required_exports": [
      ".sc",
      ".step",
      ".stl",
      ".png"
    ]
  },
  "acceptance_criteria": [
    "Đúng 7 body MS_01..MS_07",
    "faces >= 2*Z trên MS_01..MS_04",
    "Rãnh càng cua Ø26 rộng 3.2, 3 vấu chó, rãnh then 5x2",
    "Không giao cắt thể tích",
    "Đủ model.* và mainshaft.*"
  ],
  "design_dir": "D:\\AI-Office-SolidCraft\\designs\\JOB-20261225-190809-A69781",
  "max_retries": 3,
  "attempt": 3,
  "previous_feedback": "1. Correct the assembly Z-stacking: Ensure MS_06 is at Z=-10..0, MS_01 at Z=0..128, MS_02 at Z=20..34.5, MS_03 at Z=35..48, MS_04 at Z=52..62, MS_05 at Z=62..66, and MS_07 at Z=66..78. 2. Re-implement the MS_04 keyway using a sketch-based cut. 3. Re-calculate the 3-lug positions for MS_03 using polar coordinates (r, theta) to ensure exact 120-degree spacing. 4. Verify that all 7 bodies are present and correctly named in the final assembly."
}
PREVIOUS_FEEDBACK:
1. Correct the assembly Z-stacking: Ensure MS_06 is at Z=-10..0, MS_01 at Z=0..128, MS_02 at Z=20..34.5, MS_03 at Z=35..48, MS_04 at Z=52..62, MS_05 at Z=62..66, and MS_07 at Z=66..78. 2. Re-implement the MS_04 keyway using a sketch-based cut. 3. Re-calculate the 3-lug positions for MS_03 using polar coordinates (r, theta) to ensure exact 120-degree spacing. 4. Verify that all 7 bodies are present and correctly named in the final assembly.
OUTPUT: Create valid SolidCraft CLI JSON at model.json in this directory. Do not use unverified command ids. Also create each requested non-native export (for example a valid SVG drawing) in this directory.
TASK PROMPT:
Create a valid model.json and requested exports for this ticket.
SOLIDCRAFT COOKBOOK:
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

COMMAND INDEX:
{
  "cli_version": "0.68.0",
  "usage_verified": ["run", "eval", "snapshot", "render", "mcp", "commands", "exec"],
  "mcp": {"headless": true, "allow_path": true, "compact": true, "strict_schema": "call_command/batch validation; --param-check strict", "gpu_render": "--render-gpu"},
  "exports": ["step", "stl", "json"],
  "2d_export": "No DXF/SVG/PDF native format reported by file.export schema; SVG side profile can be generated from measured plate geometry by office tooling."
}

PASSING PLATE EXAMPLE:
{
  "commands": [
    {
      "command": "solid.box",
      "params": {
        "length": 100,
        "width": 60,
        "height": 10,
        "name": "Mounting plate"
      }
    },
    {
      "command": "solid.cylinder",
      "params": {
        "diameter": 6,
        "height": 10,
        "base": [
          10,
          10,
          0
        ],
        "operation": "cut",
        "name": "Through hole 1"
      }
    },
    {
      "command": "solid.cylinder",
      "params": {
        "diameter": 6,
        "height": 10,
        "base": [
          90,
          10,
          0
        ],
        "operation": "cut",
        "name": "Through hole 2"
      }
    },
    {
      "command": "solid.cylinder",
      "params": {
        "diameter": 6,
        "height": 10,
        "base": [
          10,
          50,
          0
        ],
        "operation": "cut",
        "name": "Through hole 3"
      }
    },
    {
      "command": "solid.cylinder",
      "params": {
        "diameter": 6,
        "height": 10,
        "base": [
          90,
          50,
          0
        ],
        "operation": "cut",
        "name": "Through hole 4"
      }
    }
  ]
}
PREVIOUS model.json (do not repeat rejected syntax):
{
  "commands": [
    {
      "command": "sketch.create",
      "params": {
        "plane": "XY",
        "offset": 20,
        "name": "MS_02_GearProfile"
      }
    },
    {
      "command": "sketch.line",
      "params": {
        "points": [
          [
            19.418620195761502,
            -1.7796599935840405
          ],
          [
            23.980818002398117,
            -0.9593580853145574
          ],
          [
            23.980818002398117,
            0.9593580853145574
          ],
          [
            19.418620195761502,
            1.7796599935840405
          ],
          [
            19.13341779542257,
            3.7632862588178035
          ],
          [
            23.27970878113121,
            5.8356798289250325
          ],
          [
            22.73914396852687,
            7.676674513004183
          ],
          [
            18.130641474820905,
            7.178428777351219
          ],
          [
            17.298139676115586,
            9.001353439655382
          ],
          [
            20.692616004176106,
            12.157945669549399
          ],
          [
            19.655279725221906,
            13.772072426591457
          ],
          [
            15.373826008666986,
            11.995643953337167
          ],
          [
            14.061469156247554,
            13.51018449792225
          ],
          [
            16.42913054228853,
            17.495247058113875
          ],
          [
            14.979061613028943,
            18.751738937844742
          ],
          [
            11.371514590954673,
            15.841043397065263
          ],
          [
            9.685622032117418,
            16.92450075632843
          ],
          [
            10.834654631666256,
            21.415187578270544
          ],
          [
            9.089329012857917,
            22.212251081239366
          ],
          [
            6.4479506900844985,
            18.403095715075732
          ],
          [
            4.525103413557313,
            18.967694617338502
          ],
          [
            4.362419438958556,
            23.600196961860224
          ],
          [
            2.463233032386188,
            23.873258743375644
          ],
          [
            1.0020121717429793,
            19.4742386656752
          ],
          [
            -1.002012171742977,
            19.4742386656752
          ],
          [
            -2.4632330323861855,
            23.873258743375644
          ],
          [
            -4.362419438958553,
            23.600196961860224
          ],
          [
            -4.525103413557311,
            18.967694617338502
          ],
          [
            -6.447950690084497,
            18.403095715075736
          ],
          [
            -9.089329012857915,
            22.212251081239366
          ],
          [
            -10.834654631666252,
            21.415187578270544
          ],
          [
            -9.685622032117417,
            16.92450075632843
          ],
          [
            -11.371514590954673,
            15.841043397065262
          ],
          [
            -14.97906161302894,
            18.75173893784475
          ],
          [
            -16.42913054228853,
            17.495247058113875
          ],
          [
            -14.061469156247549,
            13.510184497922255
          ],
          [
            -15.373826008666986,
            11.995643953337167
          ],
          [
            -19.655279725221902,
            13.772072426591464
          ],
          [
            -20.692616004176102,
            12.157945669549402
          ],
          [
            -17.298139676115582,
            9.001353439655391
          ],
          [
            -18.130641474820905,
            7.1784287773512165
          ],
          [
            -22.739143968526868,
            7.676674513004185
          ],
          [
            -23.27970878113121,
            5.835679828925029
          ],
          [
            -19.13341779542257,
            3.7632862588178067
          ],
          [
            -19.418620195761502,
            1.7796599935840391
          ],
          [
            -23.980818002398117,
            0.9593580853145635
          ],
          [
            -23.980818002398117,
            -0.9593580853145575
          ],
          [
            -19.418620195761502,
            -1.7796599935840343
          ],
          [
            -19.13341779542257,
            -3.7632862588178018
          ],
          [
            -23.279708781131212,
            -5.835679828925023
          ],
          [
            -22.73914396852687,
            -7.67667451300418
          ],
          [
            -18.130641474820905,
            -7.178428777351211
          ],
          [
            -17.298139676115582,
            -9.001353439655386
          ],
          [
            -20.692616004176106,
            -12.157945669549395
          ],
          [
            -19.655279725221902,
            -13.77207242659146
          ],
          [
            -15.373826008666988,
            -11.995643953337163
          ],
          [
            -14.06146915624755,
            -13.510184497922253
          ],
          [
            -16.429130542288533,
            -17.495247058113872
          ],
          [
            -14.979061613028943,
            -18.751738937844742
          ],
          [
            -11.371514590954671,
            -15.841043397065263
          ],
          [
            -9.685622032117413,
            -16.924500756328435
          ],
          [
            -10.834654631666249,
            -21.415187578270547
          ],
          [
            -9.08932901285792,
            -22.212251081239362
          ],
          [
            -6.447950690084501,
            -18.403095715075732
          ],
          [
            -4.525103413557311,
            -18.967694617338502
          ],
          [
            -4.362419438958554,
            -23.600196961860224
          ],
          [
            -2.4632330323861966,
            -23.873258743375644
          ],
          [
            -1.002012171742986,
            -19.4742386656752
          ],
          [
            1.0020121717429789,
            -19.4742386656752
          ],
          [
            2.4632330323861877,
            -23.873258743375644
          ],
          [
            4.362419438958545,
            -23.600196961860227
          ],
          [
            4.525103413557304,
            -18.967694617338505
          ],
          [
            6.447950690084493,
            -18.403095715075736
          ],
          [
            9.089329012857913,
            -22.212251081239366
          ],
          [
            10.83465463166624,
            -21.415187578270547
          ],
          [
            9.685622032117408,
            -16.924500756328438
          ],
          [
            11.371514590954678,
            -15.84104339706526
          ],
          [
            14.979061613028954,
            -18.751738937844735
          ],
          [
            16.429130542288526,
            -17.495247058113875
          ],
          [
            14.061469156247554,
            -13.51018449792225
          ],
          [
            15.373826008666992,
            -11.99564395333716
          ],
          [
            19.65527972522191,
            -13.77207242659145
          ],
          [
            20.692616004176102,
            -12.157945669549404
          ],
          [
            17.298139676115586,
            -9.001353439655384
          ],
          [
            18.130641474820905,
            -7.178428777351218
          ],
          [
            22.73914396852687,
            -7.676674513004178
          ],
          [
            23.279708781131205,
            -5.835679828925041
          ],
          [
            19.13341779542257,
            -3.763286258817809
          ]
        ],
        "closed": true
      }
    },
    {
      "command": "sketch.finish",
      "params": {}
    },
    {
      "command": "solid.extrude",
      "params": {
        "distance": 10,
        "operation": "new_body",
        "name": "MS_02 22T gear",
        "body_name": "MS_02"
      }
    },
    {
      "command": "solid.cylinder",
      "params": {
        "diameter": 30,
        "height": 4.5,
        "base": [
          0,
          0,
          30
        ],
        "operation": "join",
        "name": "MS_02 clutch collar",
        "body_name": "MS_02",
        "targets": [
          "MS_02"
        ]
      }
    },
    {
      "command": "sketch.create",
      "params": {
        "plane": "XY",
        "offset": 30.65,
        "name": "MS_02_RetainingRingGroove_Profile"
      }
    },
    {
      "command": "sketch.circle.center",
      "params": {
        "center": [
          0,
          0
        ],
        "diameter": 30,
        "id": "MS_02_GrooveOuter"
      }
    },
    {
      "command": "sketch.circle.center",
      "params": {
        "center": [
          0,
          0
        ],
        "diameter": 26,
        "id": "MS_02_GrooveRoot"
      }
    },
    {
      "command": "sketch.finish",
      "params": {}
    },
    {
      "command": "solid.extrude",
      "params": {
        "distance": 3.2,
        "operation": "cut",
        "name": "MS_02 annular retaining ring groove",
        "body_name": "MS_02",
        "targets": [
          "MS_02"
        ]
      }
    },
    {
      "command": "solid.cylinder",
      "params": {
        "diameter": 17,
        "height": 14.5,
        "base": [
          0,
          0,
          20
        ],
        "operation": "cut",
        "name": "MS_02 full bore",
        "body_name": "MS_02",
        "targets": [
          "MS_02"
        ]
      }
    },
    {
      "command": "sketch.create",
      "params": {
        "plane": "XY",
        "offset": 38,
        "name": "MS_03_GearProfile"
      }
    },
    {
      "command": "sketch.line",
      "params": {
        "points": [
          [
            21.942772760674085,
            -1.8425861101775869
          ],
          [
            26.502189003009963,
            -0.9717911548978724
          ],
          [
            26.502189003009963,
            0.9717911548978724
          ],
          [
            21.942772760674085,
            1.8425861101775869
          ],
          [
            21.671987287482708,
            3.8994059818372233
          ],
          [
            25.8506668699512,
            5.920593076610429
          ],
          [
            25.347630752451714,
            7.7979494251607
          ],
          [
            20.718194532372046,
            7.459009003801316
          ],
          [
            19.92429169530175,
            9.375660000262899
          ],
          [
            23.43746450995215,
            12.409498674190404
          ],
          [
            22.465673355054278,
            14.092690328819558
          ],
          [
            18.081705585124162,
            12.567112760411183
          ],
          [
            16.818788550534823,
            14.21297828368139
          ],
          [
            19.427037675841287,
            18.052717444790495
          ],
          [
            18.0527174447905,
            19.427037675841284
          ],
          [
            14.212978283681393,
            16.81878855053482
          ],
          [
            12.567112760411188,
            18.08170558512416
          ],
          [
            14.092690328819558,
            22.465673355054278
          ],
          [
            12.40949867419041,
            23.437464509952147
          ],
          [
            9.375660000262904,
            19.924291695301747
          ],
          [
            7.459009003801318,
            20.718194532372046
          ],
          [
            7.797949425160705,
            25.347630752451714
          ],
          [
            5.920593076610437,
            25.8506668699512
          ],
          [
            3.899405981837231,
            21.671987287482708
          ],
          [
            1.842586110177586,
            21.942772760674085
          ],
          [
            0.9717911548978724,
            26.502189003009963
          ],
          [
            -0.9717911548978692,
            26.502189003009963
          ],
          [
            -1.8425861101775836,
            21.942772760674085
          ],
          [
            -3.8994059818372233,
            21.671987287482708
          ],
          [
            -5.920593076610428,
            25.8506668699512
          ],
          [
            -7.797949425160696,
            25.347630752451717
          ],
          [
            -7.459009003801311,
            20.718194532372046
          ],
          [
            -9.375660000262892,
            19.924291695301754
          ],
          [
            -12.409498674190402,
            23.43746450995215
          ],
          [
            -14.092690328819552,
            22.465673355054278
          ],
          [
            -12.567112760411183,
            18.081705585124165
          ],
          [
            -14.212978283681387,
            16.818788550534823
          ],
          [
            -18.0527174447905,
            19.427037675841284
          ],
          [
            -19.42703767584128,
            18.052717444790503
          ],
          [
            -16.81878855053482,
            14.21297828368139
          ],
          [
            -18.081705585124155,
            12.567112760411195
          ],
          [
            -22.46567335505427,
            14.092690328819565
          ],
          [
            -23.437464509952143,
            12.409498674190417
          ],
          [
            -19.924291695301747,
            9.375660000262904
          ],
          [
            -20.718194532372042,
            7.459009003801325
          ],
          [
            -25.347630752451714,
            7.797949425160707
          ],
          [
            -25.850666869951198,
            5.920593076610438
          ],
          [
            -21.671987287482708,
            3.8994059818372273
          ],
          [
            -21.942772760674085,
            1.8425861101775924
          ],
          [
            -26.502189003009963,
            0.971791154897874
          ],
          [
            -26.502189003009963,
            -0.9717911548978676
          ],
          [
            -21.942772760674085,
            -1.8425861101775869
          ],
          [
            -21.671987287482708,
            -3.8994059818372127
          ],
          [
            -25.850666869951205,
            -5.9205930766104204
          ],
          [
            -25.347630752451717,
            -7.797949425160689
          ],
          [
            -20.718194532372046,
            -7.4590090038013095
          ],
          [
            -19.924291695301754,
            -9.375660000262892
          ],
          [
            -23.437464509952154,
            -12.4094986741904
          ],
          [
            -22.46567335505428,
            -14.092690328819549
          ],
          [
            -18.081705585124165,
            -12.567112760411181
          ],
          [
            -16.818788550534833,
            -14.212978283681378
          ],
          [
            -19.427037675841294,
            -18.05271744479049
          ],
          [
            -18.052717444790513,
            -19.427037675841273
          ],
          [
            -14.212978283681407,
            -16.81878855053481
          ],
          [
            -12.567112760411195,
            -18.081705585124155
          ],
          [
            -14.092690328819575,
            -22.465673355054264
          ],
          [
            -12.409498674190408,
            -23.437464509952147
          ],
          [
            -9.375660000262906,
            -19.924291695301747
          ],
          [
            -7.459009003801334,
            -20.71819453237204
          ],
          [
            -7.79794942516073,
            -25.347630752451707
          ],
          [
            -5.92059307661044,
            -25.850666869951198
          ],
          [
            -3.899405981837238,
            -21.671987287482704
          ],
          [
            -1.8425861101775936,
            -21.94277276067408
          ],
          [
            -0.9717911548978875,
            -26.502189003009963
          ],
          [
            0.9717911548978777,
            -26.502189003009963
          ],
          [
            1.8425861101775856,
            -21.942772760674085
          ],
          [
            3.8994059818372104,
            -21.671987287482708
          ],
          [
            5.920593076610408,
            -25.850666869951205
          ],
          [
            7.797949425160698,
            -25.347630752451714
          ],
          [
            7.459009003801309,
            -20.718194532372046
          ],
          [
            9.375660000262881,
            -19.924291695301758
          ],
          [
            12.409498674190377,
            -23.437464509952164
          ],
          [
            14.092690328819549,
            -22.46567335505428
          ],
          [
            12.567112760411174,
            -18.08170558512417
          ],
          [
            14.212978283681386,
            -16.818788550534823
          ],
          [
            18.05271744479049,
            -19.427037675841294
          ],
          [
            19.427037675841287,
            -18.052717444790495
          ],
          [
            16.81878855053482,
            -14.212978283681393
          ],
          [
            18.081705585124155,
            -12.567112760411195
          ],
          [
            22.465673355054264,
            -14.092690328819579
          ],
          [
            23.437464509952147,
            -12.40949867419041
          ],
          [
            19.924291695301747,
            -9.375660000262908
          ],
          [
            20.71819453237204,
            -7.459009003801335
          ],
          [
            25.347630752451707,
            -7.7979494251607315
          ],
          [
            25.850666869951198,
            -5.920593076610442
          ],
          [
            21.671987287482704,
            -3.8994059818372393
          ]
        ],
        "closed": true
      }
    },
    {
      "command": "sketch.finish",
      "params": {}
    },
    {
      "command": "solid.extrude",
      "params": {
        "distance": 10,
        "operation": "new_body",
        "name": "MS_03 24T gear",
        "body_name": "MS_03"
      }
    },
    {
      "command": "solid.cylinder",
      "params": {
        "diameter": 17,
        "height": 10,
        "base": [
          0,
          0,
          38
        ],
        "operation": "cut",
        "name": "MS_03 full bore",
        "body_name": "MS_03",
        "targets": [
          "MS_03"
        ]
      }
    },
    {
      "command": "sketch.create",
      "params": {
        "plane": "XY",
        "offset": 52,
        "name": "MS_04_GearProfile"
      }
    },
    {
      "command": "sketch.line",
      "params": {
        "points": [
          [
            15.790972235461878,
            -1.771241332758512
          ],
          [
            20.365657140391843,
            -0.9960468061325545
          ],
          [
            20.365657140391843,
            0.9960468061325545
          ],
          [
            15.790972235461878,
            1.771241332758512
          ],
          [
            15.444460299193102,
            3.7364081772001554
          ],
          [
            19.478125803674587,
            6.029487140398111
          ],
          [
            18.796789660889527,
            7.9014428077583805
          ],
          [
            14.23285987020427,
            7.065252997248497
          ],
          [
            13.235118514883482,
            8.793391717476736
          ],
          [
            16.24124502851336,
            12.327775952043822
          ],
          [
            14.96075193721365,
            13.853808193892322
          ],
          [
            10.958054549959794,
            11.507090878241359
          ],
          [
            9.429426108132818,
            12.789762439985475
          ],
          [
            11.045430407665068,
            17.139153045277002
          ],
          [
            9.320226732726775,
            18.135199851409556
          ],
          [
            6.361546127329064,
            14.561003772743986
          ],
          [
            4.486405749233308,
            15.243499055441514
          ],
          [
            4.517373866460941,
            19.883295334290434
          ],
          [
            2.5555446323761637,
            20.229218759802205
          ],
          [
            0.997741355320792,
            15.858644714725235
          ],
          [
            -0.99774135532079,
            15.858644714725235
          ],
          [
            -2.5555446323761615,
            20.229218759802205
          ],
          [
            -4.517373866460939,
            19.883295334290434
          ],
          [
            -4.486405749233306,
            15.243499055441514
          ],
          [
            -6.361546127329059,
            14.561003772743987
          ],
          [
            -9.320226732726768,
            18.13519985140956
          ],
          [
            -11.045430407665064,
            17.139153045277006
          ],
          [
            -9.429426108132814,
            12.789762439985477
          ],
          [
            -10.958054549959789,
            11.507090878241362
          ],
          [
            -14.960751937213645,
            13.853808193892327
          ],
          [
            -16.24124502851336,
            12.327775952043826
          ],
          [
            -13.23511851488348,
            8.793391717476737
          ],
          [
            -14.232859870204267,
            7.0652529972485025
          ],
          [
            -18.796789660889523,
            7.901442807758383
          ],
          [
            -19.478125803674587,
            6.029487140398114
          ],
          [
            -15.444460299193102,
            3.736408177200156
          ],
          [
            -15.790972235461878,
            1.7712413327585161
          ],
          [
            -20.36565714039184,
            0.9960468061325582
          ],
          [
            -20.365657140391843,
            -0.9960468061325534
          ],
          [
            -15.790972235461878,
            -1.7712413327585124
          ],
          [
            -15.444460299193102,
            -3.736408177200152
          ],
          [
            -19.47812580367459,
            -6.02948714039811
          ],
          [
            -18.796789660889527,
            -7.901442807758379
          ],
          [
            -14.232859870204269,
            -7.065252997248499
          ],
          [
            -13.235118514883482,
            -8.793391717476734
          ],
          [
            -16.241245028513365,
            -12.32777595204382
          ],
          [
            -14.960751937213649,
            -13.853808193892322
          ],
          [
            -10.958054549959792,
            -11.50709087824136
          ],
          [
            -9.429426108132823,
            -12.78976243998547
          ],
          [
            -11.045430407665068,
            -17.139153045277002
          ],
          [
            -9.32022673272679,
            -18.13519985140955
          ],
          [
            -6.361546127329066,
            -14.561003772743986
          ],
          [
            -4.48640574923331,
            -15.243499055441514
          ],
          [
            -4.517373866460931,
            -19.883295334290434
          ],
          [
            -2.555544632376171,
            -20.2292187598022
          ],
          [
            -0.9977413553207869,
            -15.858644714725235
          ],
          [
            0.9977413553207809,
            -15.858644714725235
          ],
          [
            2.5555446323761632,
            -20.229218759802205
          ],
          [
            4.517373866460923,
            -19.883295334290437
          ],
          [
            4.486405749233303,
            -15.243499055441516
          ],
          [
            6.361546127329061,
            -14.561003772743987
          ],
          [
            9.320226732726782,
            -18.135199851409553
          ],
          [
            11.045430407665062,
            -17.139153045277006
          ],
          [
            9.429426108132818,
            -12.789762439985473
          ],
          [
            10.958054549959789,
            -11.507090878241364
          ],
          [
            14.96075193721365,
            -13.853808193892322
          ],
          [
            16.241245028513354,
            -12.327775952043835
          ],
          [
            13.23511851488348,
            -8.793391717476739
          ],
          [
            14.232859870204264,
            -7.0652529972485105
          ],
          [
            18.796789660889523,
            -7.901442807758386
          ],
          [
            19.47812580367458,
            -6.0294871403981345
          ],
          [
            15.444460299193098,
            -3.7364081772001647
          ]
        ],
        "closed": true
      }
    },
    {
      "command": "sketch.finish",
      "params": {}
    },
    {
      "command": "solid.extrude",
      "params": {
        "distance": 10,
        "operation": "new_body",
        "name": "MS_04 18T gear",
        "body_name": "MS_04"
      }
    },
    {
      "command": "solid.cylinder",
      "params": {
        "diameter": 17,
        "height": 10,
        "base": [
          0,
          0,
          52
        ],
        "operation": "cut",
        "name": "MS_04 full bore",
        "body_name": "MS_04",
        "targets": [
          "MS_04"
        ]
      }
    },
    {
      "command": "solid.box",
      "params": {
        "length": 10.5,
        "width": 5,
        "height": 10,
        "corner": [
          0,
          -2.5,
          52
        ],
        "operation": "cut",
        "targets": [
          "MS_04"
        ],
        "name": "MS_04 5x2 internal keyway"
      }
    },
    {
      "command": "solid.cylinder",
      "params": {
        "diameter": 24,
        "height": 4,
        "base": [
          0,
          0,
          62
        ],
        "operation": "new_body",
        "name": "MS_05 spacer OD24",
        "body_name": "MS_05"
      }
    },
    {
      "command": "solid.cylinder",
      "params": {
        "diameter": 17,
        "height": 4,
        "base": [
          0,
          0,
          62
        ],
        "operation": "cut",
        "name": "MS_05 ID17 bore",
        "body_name": "MS_05",
        "targets": [
          "MS_05"
        ]
      }
    },
    {
      "command": "solid.cylinder",
      "params": {
        "diameter": 32,
        "height": 10,
        "base": [
          0,
          0,
          -10
        ],
        "operation": "new_body",
        "name": "MS_06 6201 bearing OD32",
        "body_name": "MS_06"
      }
    },
    {
      "command": "solid.cylinder",
      "params": {
        "diameter": 12,
        "height": 10,
        "base": [
          0,
          0,
          -10
        ],
        "operation": "cut",
        "name": "MS_06 ID12 bore",
        "body_name": "MS_06",
        "targets": [
          "MS_06"
        ]
      }
    },
    {
      "command": "solid.cylinder",
      "params": {
        "diameter": 40,
        "height": 12,
        "base": [
          0,
          0,
          66
        ],
        "operation": "new_body",
        "name": "MS_07 6203 bearing OD40",
        "body_name": "MS_07"
      }
    },
    {
      "command": "solid.cylinder",
      "params": {
        "diameter": 17,
        "height": 12,
        "base": [
          0,
          0,
          66
        ],
        "operation": "cut",
        "name": "MS_07 ID17 bore",
        "body_name": "MS_07",
        "targets": [
          "MS_07"
        ]
      }
    },
    {
      "command": "sketch.create",
      "params": {
        "plane": "XY",
        "offset": 6,
        "name": "MS_01_GearProfile"
      }
    },
    {
      "command": "sketch.line",
      "params": {
        "points": [
          [
            10.374666720896274,
            -1.6174951098310486
          ],
          [
            14.965673884706865,
            -1.014201743541655
          ],
          [
            14.965673884706865,
            1.014201743541655
          ],
          [
            10.374666720896274,
            1.6174951098310486
          ],
          [
            9.937998620367402,
            3.389127235967336
          ],
          [
            13.722769170525574,
            6.056864394426612
          ],
          [
            12.780123067823578,
            7.852926484520512
          ],
          [
            8.434623703955465,
            6.253568818896341
          ],
          [
            7.224654801778933,
            7.61934137541642
          ],
          [
            9.336143416673076,
            11.740375892760502
          ],
          [
            7.66680007328108,
            12.892640405919076
          ],
          [
            4.562310044673253,
            9.457025275226536
          ],
          [
            2.856229634631706,
            10.104056228775235
          ],
          [
            2.810719718785871,
            14.734308760930329
          ],
          [
            0.797105576906834,
            14.978805783481674
          ],
          [
            -0.3551738640472726,
            10.493991210511744
          ],
          [
            -2.1665233205111147,
            10.27405356719934
          ],
          [
            -4.358605993830587,
            14.352789059640779
          ],
          [
            -6.255196200973218,
            13.633507270226918
          ],
          [
            -5.191291720823633,
            9.126910225772356
          ],
          [
            -6.692951892361239,
            8.09038904914579
          ],
          [
            -10.529427600156849,
            10.683218354646467
          ],
          [
            -11.874507912496433,
            9.164936542936871
          ],
          [
            -8.838147206206544,
            5.668964099500317
          ],
          [
            -9.686105844485512,
            4.0533138996904245
          ],
          [
            -14.288084236645616,
            4.566251071340588
          ],
          [
            -14.773512964600156,
            2.59678930311858
          ],
          [
            -10.460289677867701,
            0.9123266164562033
          ],
          [
            -10.460289677867703,
            -0.912326616456196
          ],
          [
            -14.773512964600158,
            -2.5967893031185696
          ],
          [
            -14.288084236645618,
            -4.566251071340578
          ],
          [
            -9.686105844485516,
            -4.053313899690418
          ],
          [
            -8.838147206206548,
            -5.668964099500312
          ],
          [
            -11.874507912496437,
            -9.164936542936863
          ],
          [
            -10.529427600156858,
            -10.68321835464646
          ],
          [
            -6.692951892361247,
            -8.090389049145783
          ],
          [
            -5.1912917208236395,
            -9.126910225772352
          ],
          [
            -6.255196200973227,
            -13.633507270226913
          ],
          [
            -4.358605993830587,
            -14.352789059640779
          ],
          [
            -2.1665233205111196,
            -10.27405356719934
          ],
          [
            -0.35517386404728213,
            -10.493991210511744
          ],
          [
            0.7971055769068137,
            -14.978805783481675
          ],
          [
            2.810719718785864,
            -14.73430876093033
          ],
          [
            2.856229634631697,
            -10.104056228775237
          ],
          [
            4.562310044673248,
            -9.457025275226538
          ],
          [
            7.666800073281071,
            -12.892640405919082
          ],
          [
            9.336143416673076,
            -11.740375892760502
          ],
          [
            7.224654801778931,
            -7.619341375416423
          ],
          [
            8.434623703955461,
            -6.2535688188963485
          ],
          [
            12.780123067823569,
            -7.852926484520525
          ],
          [
            13.722769170525572,
            -6.056864394426617
          ],
          [
            9.9379986203674,
            -3.3891272359673423
          ]
        ],
        "closed": true
      }
    },
    {
      "command": "sketch.finish",
      "params": {}
    },
    {
      "command": "solid.extrude",
      "params": {
        "distance": 10,
        "operation": "new_body",
        "name": "MS_01 integral 13T gear",
        "body_name": "MS_01"
      }
    },
    {
      "command": "solid.cylinder",
      "params": {
        "diameter": 17,
        "height": 128,
        "base": [
          0,
          0,
          0
        ],
        "operation": "join",
        "name": "MS_01 main shaft ?17",
        "body_name": "MS_01",
        "targets": [
          "MS_01"
        ]
      }
    },
    {
      "command": "solid.cylinder",
      "params": {
        "diameter": 12,
        "height": 10,
        "base": [
          0,
          0,
          -10
        ],
        "operation": "join",
        "name": "MS_01 left stub ?12",
        "body_name": "MS_01",
        "targets": [
          "MS_01"
        ]
      }
    },
    {
      "command": "sketch.create",
      "params": {
        "plane": "XY",
        "offset": 35,
        "name": "MS_03_Lug1_Profile"
      }
    },
    {
      "command": "sketch.line",
      "params": {
        "points": [
          [
            8.6,
            3.0
          ],
          [
            21.95,
            2.0
          ],
          [
            21.95,
            -2.0
          ],
          [
            8.6,
            -3.0
          ]
        ],
        "closed": true
      }
    },
    {
      "command": "sketch.finish",
      "params": {}
    },
    {
      "command": "solid.extrude",
      "params": {
        "distance": 3,
        "operation": "join",
        "name": "MS_03 Face Lug 1",
        "body_name": "MS_03",
        "targets": [
          "MS_03"
        ]
      }
    },
    {
      "command": "sketch.create",
      "params": {
        "plane": "XY",
        "offset": 35,
        "name": "MS_03_Lug2_Profile"
      }
    },
    {
      "command": "sketch.line",
      "params": {
        "points": [
          [
            -6.898076211,
            5.947818473
          ],
          [
            -12.707050808,
            18.009257613
          ],
          [
            -9.242949192,
            20.009257613
          ],
          [
            -1.701923789,
            8.947818473
          ]
        ],
        "closed": true
      }
    },
    {
      "command": "sketch.finish",
      "params": {}
    },
    {
      "command": "solid.extrude",
      "params": {
        "distance": 3,
        "operation": "join",
        "name": "MS_03 Face Lug 2",
        "body_name": "MS_03",
        "targets": [
          "MS_03"
        ]
      }
    },
    {
      "command": "sketch.create",
      "params": {
        "plane": "XY",
        "offset": 35,
        "name": "MS_03_Lug3_Profile"
      }
    },
    {
      "command": "sketch.line",
      "params": {
        "points": [
          [
            -1.701923789,
            -8.947818473
          ],
          [
            -9.242949192,
            -20.009257613
          ],
          [
            -12.707050808,
            -18.009257613
          ],
          [
            -6.898076211,
            -5.947818473
          ]
        ],
        "closed": true
      }
    },
    {
      "command": "sketch.finish",
      "params": {}
    },
    {
      "command": "solid.extrude",
      "params": {
        "distance": 3,
        "operation": "join",
        "name": "MS_03 Face Lug 3",
        "body_name": "MS_03",
        "targets": [
          "MS_03"
        ]
      }
    }
  ]
}
