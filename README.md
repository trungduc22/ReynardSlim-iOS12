# ReynardSlim-iOS12

Bản đóng gói **Reynard Slim & UltraLite (`0.23.1-slim3`)** cho thiết bị **iOS 12 jailbroken 1 GB RAM** (iPhone 6 / iPhone 5s / iPad mini 2…), tối ưu **độ mượt khi gõ phím 60 Hz** (Gemini / ChatGPT web), cắt sâu ~20 MB rác `GeckoView.framework` và ổn định bộ nhớ, tương thích Cydia / Sileo & **RepoDrop**.

> Muốn bản **tự biên dịch từ mã nguồn C++/Swift** với vá JIT `vm_protect` mới nhất, Audio Mixing, và `XUL` cắt WebRTC/Accessibility? Xem thêm repo chị em: [trungduc22/ReynardLite-iOS12](https://github.com/trungduc22/ReynardLite-iOS12).

## Nguồn gốc & Ghi công
- Nhân & giao diện iOS gốc: [minh-ton/reynard-browser](https://github.com/minh-ton/reynard-browser)
- Backport iOS 12.0 & EAGL/JIT/SQLite fixes: [MCPEngu/reynard-browser-ios12](https://github.com/MCPEngu/reynard-browser-ios12) (`8b58b8c`)

## Hai biến thể phát hành (`0.23.1-slim3`)
1. **Smooth (`com.mcpengu1.reynard`)** — `prefs/zz-reynard-slim-1gb.js`: giữ `Reynard Helper.appex` + `extensions.webextensions.remote = true` để chạy uBlock Origin / WebExtensions hàng ngày.
2. **UltraLite (`com.trungduc22.reynard.ultralite`)** — `prefs/zz-reynard-ultralite-1gb.js`: tắt tiến trình extension riêng (`extensions.webextensions.remote = false`), hạ WebRender surface pool (`8→4`), Canvas2D cache (`16→4`), `dom.workers.maxPerDomain = 2` → tiết kiệm thêm ~80–150 MB RAM nếu chặn quảng cáo qua DNS/hosts.

## Điểm tối ưu chung của `0.23.1-slim3`
- **Gỡ ~20 MB rác chết trong `GeckoView.framework/Frameworks/`:** `chrome/pdfjs`, `chrome/devtools`, `chrome/devtools-startup`, `chrome/remote`, `hyphenation/`, `modules/translations`, `TranslationsParent.sys.mjs`, `dictionaries/`, `Push/TelemetryStartup/ProfileComponents.manifest` + dọn `chrome.manifest` & đồng bộ SHA-1/SHA-256 `CodeResources`.
- **Ưu tiên độ mượt gõ phím (Gemini Angular / ChatGPT):** `content.notify.interval = 16666` (60 Hz), `ui.caretBlinkTime = 0`, `ui.prefersReducedMotion = 1`, tắt spellcheck/performance observers, nới SpiderMonkey GC (`high_water_mark = 64`, `nursery.max_kb = 8192`, RAM cache `24 MB`).
- **Ép giải mã video H.264 phần cứng:** tắt giải mã mềm VP9/AV1, giữ VideoToolbox + FFmpeg fallback.
- **Gọn bundle & tương thích iOS 12:** gỡ `OpenIn.appex` + 113 `.lproj` thừa (giữ `Base`, `en`, `en-US`, `vi`), giữ `reynard_ptrace_jit`, đóng `.deb` bằng `-Zxz`.

## Cài qua RepoDrop
```powershell
repodrop source add github trungduc22/ReynardSlim-iOS12 --prefer deb
repodrop sync
```
