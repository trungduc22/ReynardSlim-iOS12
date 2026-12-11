import hashlib
import os
import plistlib
import shutil
import struct
import tempfile
import unittest
from pathlib import Path

import build_reynard_slim as brs

REPO_ROOT = Path(__file__).resolve().parent.parent
PREFS_PATH = REPO_ROOT / "prefs" / "zz-reynard-slim-1gb.js"
ULTRALITE_PREFS_PATH = REPO_ROOT / "prefs" / "zz-reynard-ultralite-1gb.js"


def _build_synthetic_macho64(
    minos=(12, 0, 0),
    sdk=(26, 5, 0),
    dylib="@rpath/libswift_Concurrency.dylib",
) -> bytes:
    """Create a minimal 64-bit little-endian Mach-O header with LC_BUILD_VERSION and LC_LOAD_DYLIB."""
    minos_u32 = (minos[0] << 16) | (minos[1] << 8) | minos[2]
    sdk_u32 = (sdk[0] << 16) | (sdk[1] << 8) | sdk[2]

    lc_build = struct.pack("<6I", brs.LC_BUILD_VERSION, 24, 2, minos_u32, sdk_u32, 0)

    name_bytes = dylib.encode("utf-8") + b"\x00"
    raw_len = 24 + len(name_bytes)
    cmdsize = (raw_len + 7) & ~7
    padded_name = name_bytes.ljust(cmdsize - 24, b"\x00")
    lc_dylib = struct.pack("<6I", brs.LC_LOAD_DYLIB, cmdsize, 24, 0, 0, 0) + padded_name

    cmds = lc_build + lc_dylib
    header = struct.pack("<8I", brs.MH_MAGIC_64, 0x0100000C, 0, 2, 2, len(cmds), 0, 0)
    return header + cmds


class BuildReynardSlimTests(unittest.TestCase):
    def test_parse_prefs_from_repo_file(self):
        prefs = brs.parse_prefs(PREFS_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(prefs), 60)
        self.assertEqual(prefs["content.notify.interval"], "16666")
        self.assertEqual(prefs["ui.caretBlinkTime"], "0")
        self.assertEqual(prefs["ui.prefersReducedMotion"], "1")
        self.assertEqual(prefs["webgl.disabled"], "true")
        self.assertEqual(prefs["webgl.allow-in-parent"], "false")
        self.assertEqual(prefs["media.mediasource.vp9.enabled"], "false")
        self.assertEqual(prefs["javascript.options.mem.high_water_mark"], "64")
        self.assertEqual(prefs["javascript.options.mem.nursery.max_kb"], "8192")
        self.assertEqual(prefs["browser.cache.memory.capacity"], "24576")

    def test_parse_ultralite_prefs_overrides(self):
        prefs = brs.parse_prefs(ULTRALITE_PREFS_PATH.read_text(encoding="utf-8"))
        self.assertEqual(prefs["extensions.webextensions.remote"], "false")
        self.assertEqual(prefs["gfx.webrender.compositor.surface-pool-size"], "4")
        self.assertEqual(prefs["gfx.canvas.accelerated.cache-size"], "4")
        self.assertEqual(prefs["gfx.canvas.accelerated.cache-items"], "256")
        self.assertEqual(prefs["dom.workers.maxPerDomain"], "2")

    def test_patch_mobile_js_overrides_upstream_values(self):
        upstream_mobile = "\n".join(
            [
                '// comment stays',
                'pref("webgl.allow-in-parent", true);',
                'pref("media.mediasource.vp9.enabled", true);',
                'pref("browser.sessionhistory.max_total_viewers", 1);',
                'pref("browser.cache.memory.capacity", 12288);',
                'pref("extensions.webextensions.remote", true);',
            ]
        ) + "\n"
        overrides = brs.parse_prefs(PREFS_PATH.read_text(encoding="utf-8"))
        patched = brs.patch_mobile_js(upstream_mobile, overrides)
        self.assertIn('// comment stays', patched)
        self.assertIn('pref("webgl.allow-in-parent", false);', patched)
        self.assertIn('pref("media.mediasource.vp9.enabled", false);', patched)
        self.assertIn('pref("browser.sessionhistory.max_total_viewers", 0);', patched)
        self.assertIn('pref("browser.cache.memory.capacity", 24576);', patched)
        self.assertIn('pref("extensions.webextensions.remote", true);', patched)

    def test_strip_geckoview_bloat_manifest_and_code_resources(self):
        with tempfile.TemporaryDirectory() as tmp:
            fw_root = Path(tmp) / "GeckoView.framework"
            fw_inner = fw_root / "Frameworks"
            (fw_inner / "chrome" / "pdfjs").mkdir(parents=True)
            (fw_inner / "chrome" / "pdfjs" / "pdf.mjs").write_bytes(b"pdf")
            (fw_inner / "chrome" / "devtools").mkdir(parents=True)
            (fw_inner / "chrome" / "devtools" / "dt.js").write_bytes(b"dt")
            (fw_inner / "chrome" / "remote").mkdir(parents=True)
            (fw_inner / "chrome" / "remote" / "rm.js").write_bytes(b"rm")
            (fw_inner / "hyphenation").mkdir(parents=True)
            (fw_inner / "hyphenation" / "hyph_hu.hyf").write_bytes(b"hyf")
            (fw_inner / "modules" / "translations").mkdir(parents=True)
            (fw_inner / "modules" / "translations" / "cld.js").write_bytes(b"tr")
            (fw_inner / "dictionaries").mkdir(parents=True)
            (fw_inner / "dictionaries" / "en-US.dic").write_bytes(b"dic")
            (fw_inner / "actors").mkdir(parents=True)
            (fw_inner / "actors" / "TranslationsParent.sys.mjs").write_bytes(b"tp")
            (fw_inner / "chrome" / "pdfjs.manifest").write_text("resource pdf.js pdfjs/\n", encoding="utf-8")
            (fw_inner / "components").mkdir(parents=True)
            (fw_inner / "components" / "Push.manifest").write_text("push\n", encoding="utf-8")
            (fw_inner / "defaults" / "pref").mkdir(parents=True)
            (fw_inner / "chrome" / "geckoview.manifest").write_text("content geckoview geckoview/\n", encoding="utf-8")

            chrome_manifest = fw_inner / "chrome.manifest"
            chrome_manifest.write_text(
                "manifest chrome/pdfjs.manifest\n"
                "manifest chrome/devtools.manifest\n"
                "manifest chrome/geckoview.manifest\n"
                "manifest components/Push.manifest\n"
                "resource default-theme file:default-theme/\n",
                encoding="utf-8",
            )

            mobile_file = fw_inner / "defaults" / "pref" / "mobile.js"
            slim_file = fw_inner / "defaults" / "pref" / "zz-reynard-slim-1gb.js"
            mobile_bytes = b'pref("content.notify.interval", 16666);\n'
            slim_bytes = b'pref("webgl.disabled", true);\n'
            mobile_file.write_bytes(mobile_bytes)
            slim_file.write_bytes(slim_bytes)

            sig_dir = fw_root / "_CodeSignature"
            sig_dir.mkdir(parents=True)
            cr_path = sig_dir / "CodeResources"
            with open(cr_path, "wb") as f:
                plistlib.dump(
                    {
                        "files": {
                            "Frameworks/chrome/pdfjs/pdf.mjs": b"dead",
                            "Frameworks/hyphenation/hyph_hu.hyf": b"dead",
                            "Frameworks/actors/TranslationsParent.sys.mjs": b"dead",
                            "Frameworks/chrome.manifest": b"old",
                            "Frameworks/defaults/pref/mobile.js": b"old",
                        },
                        "files2": {
                            "Frameworks/chrome/pdfjs/pdf.mjs": {"hash": b"d", "hash2": b"d2"},
                            "Frameworks/dictionaries/en-US.dic": {"hash": b"d", "hash2": b"d2"},
                            "Frameworks/chrome.manifest": {"hash": b"old", "hash2": b"old2"},
                            "Frameworks/defaults/pref/mobile.js": {"hash": b"old", "hash2": b"old2"},
                        },
                    },
                    f,
                )

            removed = brs.strip_geckoview_bloat(str(fw_root))
            pruned_count = brs.sanitize_chrome_manifest(str(chrome_manifest))
            self.assertEqual(pruned_count, 3)
            manifest_text = chrome_manifest.read_text(encoding="utf-8")
            self.assertNotIn("pdfjs.manifest", manifest_text)
            self.assertNotIn("Push.manifest", manifest_text)
            self.assertIn("manifest chrome/geckoview.manifest", manifest_text)
            self.assertTrue((fw_inner / "chrome" / "geckoview.manifest").is_file())

            brs.update_code_resources(
                str(cr_path),
                str(fw_root),
                [
                    "Frameworks/chrome.manifest",
                    "Frameworks/defaults/pref/mobile.js",
                    "Frameworks/defaults/pref/zz-reynard-slim-1gb.js",
                ],
                removed_prefixes=removed,
            )

            with open(cr_path, "rb") as f:
                cr = plistlib.load(f)

            self.assertNotIn("Frameworks/chrome/pdfjs/pdf.mjs", cr["files"])
            self.assertNotIn("Frameworks/hyphenation/hyph_hu.hyf", cr["files"])
            self.assertNotIn("Frameworks/actors/TranslationsParent.sys.mjs", cr["files"])
            self.assertNotIn("Frameworks/dictionaries/en-US.dic", cr["files2"])
            self.assertEqual(
                cr["files"]["Frameworks/chrome.manifest"],
                hashlib.sha1(chrome_manifest.read_bytes()).digest(),
            )
            self.assertEqual(
                cr["files2"]["Frameworks/defaults/pref/mobile.js"]["hash2"],
                hashlib.sha256(mobile_bytes).digest(),
            )
            self.assertEqual(
                cr["files2"]["Frameworks/defaults/pref/zz-reynard-slim-1gb.js"]["hash2"],
                hashlib.sha256(slim_bytes).digest(),
            )

    def test_write_control_file_variants(self):
        with tempfile.TemporaryDirectory() as tmp:
            smooth_ctrl = Path(tmp) / "control.smooth"
            ultra_ctrl = Path(tmp) / "control.ultra"
            brs.write_control_file(str(smooth_ctrl), version="0.23.1-slim3", variant="smooth")
            brs.write_control_file(str(ultra_ctrl), version="0.23.1-slim3", variant="ultralite")

            s_txt = smooth_ctrl.read_text(encoding="utf-8")
            u_txt = ultra_ctrl.read_text(encoding="utf-8")
            self.assertIn("Package: com.mcpengu1.reynard\n", s_txt)
            self.assertIn("com.trungduc22.reynard.ultralite", s_txt)
            self.assertIn("Package: com.trungduc22.reynard.ultralite\n", u_txt)
            self.assertIn("Name: Reynard UltraLite\n", u_txt)
            self.assertIn("Conflicts: com.mcpengu1.reynard, moe.bemly.reynard\n", u_txt)

    def test_strip_bundle_bloat_keeps_helper_and_core_lproj(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / "Reynard.app"
            (app / "PlugIns" / "OpenIn.appex").mkdir(parents=True)
            (app / "PlugIns" / "OpenIn.appex" / "OpenIn").write_bytes(b"x")
            (app / "PlugIns" / "Reynard Helper.appex").mkdir(parents=True)
            (app / "PlugIns" / "Reynard Helper.appex" / "Reynard Helper").write_bytes(b"h")

            for lp in ["Base.lproj", "en.lproj", "en-US.lproj", "vi.lproj", "fr.lproj", "ja.lproj"]:
                (app / lp).mkdir()

            removed_openin, removed_lproj = brs.strip_bundle_bloat(str(app))
            self.assertTrue(removed_openin)
            self.assertEqual(removed_lproj, ["fr.lproj", "ja.lproj"])
            self.assertFalse((app / "PlugIns" / "OpenIn.appex").exists())
            self.assertTrue((app / "PlugIns" / "Reynard Helper.appex" / "Reynard Helper").is_file())
            for kept in ["Base.lproj", "en.lproj", "en-US.lproj", "vi.lproj"]:
                self.assertTrue((app / kept).is_dir())

    def test_sanitize_postinst_strips_openin_keeps_jit_and_uicache(self):
        with tempfile.TemporaryDirectory() as tmp:
            postinst = Path(tmp) / "postinst"
            postinst.write_text(
                "#!/bin/sh\n"
                "set -e\n"
                "if [ -d /Applications/Reynard.app ]; then\n"
                '\tchown -R root:wheel /Applications/Reynard.app\n'
                '\t[ -f "/Applications/Reynard.app/PlugIns/Reynard Helper.appex/Reynard Helper" ] && \\\n'
                '\t\tchmod 0755 "/Applications/Reynard.app/PlugIns/Reynard Helper.appex/Reynard Helper"\n'
                '\t[ -f "/Applications/Reynard.app/PlugIns/OpenIn.appex/OpenIn" ] && \\\n'
                '\t\tchmod 0755 "/Applications/Reynard.app/PlugIns/OpenIn.appex/OpenIn"\n'
                "fi\n"
                "if [ -f /usr/libexec/reynard_ptrace_jit ]; then\n"
                "\tchown root:wheel /usr/libexec/reynard_ptrace_jit\n"
                "\tchmod 6755 /usr/libexec/reynard_ptrace_jit\n"
                "fi\n"
                "uicache -p /Applications/Reynard.app 2>/dev/null || uicache || true\n",
                encoding="utf-8",
            )
            brs.sanitize_postinst(str(postinst))
            text = postinst.read_text(encoding="utf-8")
            self.assertNotIn("OpenIn.appex", text)
            self.assertIn("Reynard Helper.appex", text)
            self.assertIn("chmod 6755 /usr/libexec/reynard_ptrace_jit", text)
            self.assertIn("uicache", text)

    def test_inspect_macho_reads_minos_sdk_and_concurrency(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_path = Path(tmp) / "Reynard"
            bin_path.write_bytes(_build_synthetic_macho64())
            info = brs.inspect_macho(str(bin_path))
            self.assertEqual(info["magic"], brs.MH_MAGIC_64)
            self.assertEqual(info["minos"], "12.0.0")
            self.assertEqual(info["sdk"], "26.5.0")
            self.assertIn(("0xc", "@rpath/libswift_Concurrency.dylib"), info["concurrency"])


if __name__ == "__main__":
    unittest.main()
