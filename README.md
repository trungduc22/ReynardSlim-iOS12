# ReynardSlim-iOS12

Bản đóng gói **Reynard Slim (`0.23.1-slim2`)** cho thiết bị **iOS 12 jailbroken 1 GB RAM** (iPhone 6 / iPhone 5s / iPad mini 2…), tối ưu **độ mượt khi gõ phím 60 Hz** (Gemini / ChatGPT web) và ổn định bộ nhớ, tương thích Cydia / Sileo & **RepoDrop**.

## Nguồn gốc & Ghi công
- Nhân & giao diện iOS gốc: [minh-ton/reynard-browser](https://github.com/minh-ton/reynard-browser)
- Backport iOS 12.0 & EAGL/JIT/SQLite fixes: [MCPEngu/reynard-browser-ios12](https://github.com/MCPEngu/reynard-browser-ios12) (`8b58b8c`)

## Điểm khác biệt của `0.23.1-slim2`
- **Ưu tiên độ mượt gõ phím (Gemini Angular / ChatGPT):**
  - `content.notify.interval = 16666` (60 Hz), `ui.caretBlinkTime = 0`, `ui.prefersReducedMotion = 1`, `gfx.webrender.max-partial-present-rects = 2`, tắt `layout.spellcheckDefault` và các Performance/User/Resource Timing Observer.
  - Cân bằng lại SpiderMonkey GC (`high_water_mark = 64`, `nursery.max_kb = 8192`, `gc_incremental_slice_ms = 4`, RAM cache `24 MB`) để không bị khựng khi gõ.
- **Ép giải mã video H.264 phần cứng:** tắt giải mã mềm VP9/AV1, giữ VideoToolbox + FFmpeg fallback.
- **Cắt subsystem ngốn RAM/VRAM:** tắt WebGL/WebGL2, WebGPU, WebVR/XR, WebRTC, WebMIDI, Gamepad, WebSpeech, ServiceWorkers, Web Push, PDF.js, Accessibility, CSS `backdrop-filter`, Autoplay, Telemetry, ML & SafeBrowsing.
- **Gọn bundle & tương thích iOS 12:**
  - Gỡ `OpenIn.appex` và 113 gói `.lproj` thừa (giữ `Base`, `en`, `en-US`, `vi`), đồng bộ lại SHA-1/SHA-256 trong `GeckoView.framework/_CodeSignature/CodeResources`.
  - Giữ nguyên **SpiderMonkey JIT** (`jb_ptrace_jit` & `/usr/libexec/reynard_ptrace_jit`) và **`Reynard Helper.appex`** (uBlock Origin / WebExtensions).
  - Đóng `.deb` bằng `-Zxz` (không dùng `zstd` để iOS 12 Cydia/Sileo cài trực tiếp được).

## Cấu trúc repo & CI
- `prefs/zz-reynard-slim-1gb.js`: toàn bộ Gecko prefs của bản slim.
- `build_reynard_slim.py`: script giải nén, vá `mobile.js`, cập nhật `CodeResources`, cắt bloat, kiểm tra Mach-O (`minos=12.0.0`, `libswift_Concurrency`) và đóng `.deb`.
- `tests/test_build_reynard_slim.py`: unit test chạy bằng `python -m unittest discover -s tests -v`.
- `upstream.json`: ghim thông tin & SHA-256 của bản upstream `MCPEngu/reynard-browser-ios12` (được lưu ở GitHub Prerelease tag `upstream-0.23.1` để giữ git repo nhẹ, không đẩy file `.deb` 131 MB vào lịch sử git).
- `.github/workflows/ci.yml` & `.github/workflows/release.yml`: tự kiểm thử và phát hành `.deb` mỗi khi gắn tag `v*` để `repodrop sync` tự động kéo về.

## Cài qua RepoDrop
```powershell
repodrop source add github trungduc22/ReynardSlim-iOS12 --prefer deb
repodrop sync
```
