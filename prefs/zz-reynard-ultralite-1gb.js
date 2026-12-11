// Reynard UltraLite 0.23.1-slim3 — Max RAM Savings + 60 Hz Typing for 1 GB iOS 12 (A7/A8)

// Typing & UI 60 Hz responsiveness for heavy webapps (Gemini Angular / ChatGPT)
pref("content.notify.interval", 16666);
pref("content.notify.ontimer", true);
pref("ui.caretBlinkTime", 0);
pref("ui.prefersReducedMotion", 1);
pref("layout.spellcheckDefault", 0);
pref("gfx.webrender.max-partial-present-rects", 2);
pref("dom.enable_performance_observer", false);
pref("dom.enable_user_timing", false);
pref("dom.enable_resource_timing", false);

// Force HW VideoToolbox H.264 decode (disable heavy CPU VP9/AV1)
pref("media.mediasource.vp9.enabled", false);
pref("media.av1.enabled", false);
pref("media.hardware-video-decoding.enabled", true);
pref("media.ffmpeg.enabled", true);

// Heavy Web APIs OFF (keep SpiderMonkey JIT + VideoToolbox + FFmpeg)
pref("webgl.disabled", true);
pref("webgl.allow-in-parent", false);
pref("webgl.enable-webgl2", false);
pref("dom.webgpu.enabled", false);
pref("dom.webgpu.service-workers.enabled", false);
pref("dom.vr.enabled", false);
pref("dom.webxr.enabled", false);
pref("media.peerconnection.enabled", false);
pref("dom.webmidi.enabled", false);
pref("dom.gamepad.enabled", false);
pref("media.webspeech.synth.enabled", false);
pref("media.webspeech.recognition.enable", false);

// Background JS, autoplay & rendering bloat OFF
pref("dom.serviceWorkers.enabled", false);
pref("dom.push.enabled", false);
pref("dom.webnotifications.enabled", false);
pref("beacon.enabled", false);
pref("pdfjs.disabled", true);
pref("accessibility.force_disabled", 1);
pref("layout.css.backdrop-filter.enabled", false);
pref("media.autoplay.default", 5);
pref("media.autoplay.blocking_policy", 2);
pref("network.dns.disablePrefetch", true);
pref("network.http.speculative-parallel-limit", 0);
pref("network.prefetch-next", false);
pref("network.predictor.enabled", false);
pref("network.http.http3.enable", false);

// Telemetry / ML / Translations / SafeBrowsing / Studies OFF
pref("toolkit.telemetry.enabled", false);
pref("toolkit.telemetry.unified", false);
pref("toolkit.telemetry.archive.enabled", false);
pref("toolkit.telemetry.reportingpolicy.firstRun", false);
pref("datareporting.healthreport.uploadEnabled", false);
pref("datareporting.policy.dataSubmissionEnabled", false);
pref("datareporting.usage.uploadEnabled", false);
pref("telemetry.fog.init_on_shutdown", false);
pref("app.normandy.enabled", false);
pref("app.shield.optoutstudies.enabled", false);
pref("messaging-system.rsexperimentloader.enabled", false);
pref("browser.ping-centre.telemetry", false);
pref("browser.discovery.enabled", false);
pref("dom.private-attribution.submission.enabled", false);
pref("captchadetection.enabled", false);
pref("browser.safebrowsing.malware.enabled", false);
pref("browser.safebrowsing.phishing.enabled", false);
pref("browser.safebrowsing.downloads.enabled", false);
pref("browser.safebrowsing.downloads.remote.enabled", false);
pref("browser.translations.enable", false);
pref("browser.ml.enable", false);
pref("browser.ml.chat.enabled", false);
pref("extensions.getAddons.cache.enabled", false);
pref("extensions.htmlaboutaddons.recommendations.enabled", false);

// Balanced Smoothness-First GC & 1 GB RAM Caps
pref("dom.ipc.processCount", 1);
pref("dom.ipc.processCount.webIsolated", 1);
pref("fission.autostart", false);
pref("browser.sessionhistory.max_total_viewers", 0);
pref("browser.sessionhistory.max_entries", 15);
pref("browser.tabs.unloadOnLowMemory", true);
pref("browser.cache.memory.enable", true);
pref("browser.cache.memory.capacity", 24576);
pref("browser.cache.memory.max_entry_size", 4096);
pref("browser.cache.disk.enable", true);
pref("browser.cache.disk.smart_size.enabled", false);
pref("browser.cache.disk.capacity", 32768);
pref("image.mem.max_decoded_image_kb", 16384);
pref("image.mem.surfacecache.max_size_kb", 16384);
pref("image.mem.surfacecache.min_expiration_ms", 15000);
pref("image.mem.discardable", true);
pref("media.memory_cache_max_size", 12288);
pref("media.cache_size", 16384);
pref("javascript.options.mem.gc_incremental", true);
pref("javascript.options.mem.gc_incremental_slice_ms", 4);
pref("javascript.options.mem.high_water_mark", 64);
pref("javascript.options.mem.nursery.max_kb", 8192);
pref("javascript.options.mem.gc_allocation_threshold_mb", 24);
pref("javascript.options.mem.gc_high_frequency_small_heap_growth", 200);
pref("javascript.options.mem.gc_high_frequency_large_heap_growth", 150);
pref("javascript.options.mem.gc_balanced_heap_growth", 150);

// UltraLite RAM-saver overrides (~80-150 MB saved for DNS/hosts ad-block setups)
pref("extensions.webextensions.remote", false);
pref("gfx.webrender.compositor.surface-pool-size", 4);
pref("gfx.canvas.accelerated.cache-size", 4);
pref("gfx.canvas.accelerated.cache-items", 256);
pref("dom.workers.maxPerDomain", 2);
