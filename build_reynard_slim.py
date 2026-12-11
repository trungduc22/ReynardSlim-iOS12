#!/usr/bin/env python3
"""Build a smoothness-tuned, 1 GB RAM Reynard Slim/UltraLite .deb for iOS 12 jailbroken devices."""

import argparse
import hashlib
import os
import plistlib
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

KEEP_LPROJ_DEFAULT = {"Base.lproj", "en.lproj", "en-US.lproj", "vi.lproj"}
PREF_LINE_RE = re.compile(r'^\s*pref\(\s*"([^"]+)"\s*,\s*(.+?)\s*\)\s*;\s*$')

GECKOVIEW_BLOAT_DIRS = (
    "chrome/pdfjs",
    "chrome/devtools",
    "chrome/devtools-startup",
    "chrome/remote",
    "hyphenation",
    "modules/translations",
    "dictionaries",
)

GECKOVIEW_BLOAT_FILES = (
    "chrome/pdfjs.manifest",
    "chrome/devtools.manifest",
    "chrome/devtools-startup.manifest",
    "chrome/remote.manifest",
    "actors/TranslationsParent.sys.mjs",
    "components/Push.manifest",
    "components/TelemetryStartup.manifest",
    "components/ProfileComponents.manifest",
)

REMOVED_MANIFEST_REFS = {
    "chrome/pdfjs.manifest",
    "chrome/devtools.manifest",
    "chrome/devtools-startup.manifest",
    "chrome/remote.manifest",
    "components/Push.manifest",
    "components/TelemetryStartup.manifest",
    "components/ProfileComponents.manifest",
}

VARIANT_DEFAULTS = {
    "smooth": {
        "package_id": "com.mcpengu1.reynard",
        "display_name": "Reynard Slim",
        "conflicts": "moe.bemly.reynard, com.trungduc22.reynard.ultralite",
        "replaces": "moe.bemly.reynard, com.trungduc22.reynard.ultralite",
        "description": (
            "Reynard 0.23.1 iOS 12 Slim build tuned for smooth typing & 1 GB RAM stability "
            "(20MB GeckoView bloat removed; WebGL/WebGPU/WebRTC/ServiceWorkers/PDF.js/ML/Telemetry/VP9 disabled; "
            "60Hz input, reduced motion, SpiderMonkey JIT + HW H.264 + uBlock kept)."
        ),
    },
    "ultralite": {
        "package_id": "com.trungduc22.reynard.ultralite",
        "display_name": "Reynard UltraLite",
        "conflicts": "com.mcpengu1.reynard, moe.bemly.reynard",
        "replaces": "com.mcpengu1.reynard, moe.bemly.reynard",
        "description": (
            "Reynard 0.23.1 iOS 12 UltraLite build for 1 GB RAM devices using DNS/hosts ad-blocking "
            "(20MB GeckoView bloat removed; remote WebExtensions process disabled; WebRender/Canvas/Workers capped; "
            "60Hz input, reduced motion, SpiderMonkey JIT + HW H.264 kept)."
        ),
    },
}

LC_LOAD_DYLIB = 0x0000000C
LC_LOAD_WEAK_DYLIB = 0x80000018
LC_VERSION_MIN_IPHONEOS = 0x00000024
LC_BUILD_VERSION = 0x00000032
MH_MAGIC_64 = 0xFEEDFACF


def parse_prefs(js_text: str) -> Dict[str, str]:
    """Parse pref("key", value); declarations from a Gecko prefs JS file."""
    prefs: Dict[str, str] = {}
    for line in js_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("//"):
            continue
        match = PREF_LINE_RE.match(stripped)
        if match:
            key, value = match.group(1), match.group(2)
            prefs[key] = value
    return prefs


def patch_mobile_js(mobile_text: str, overrides: Dict[str, str]) -> str:
    """Replace matching pref keys in-place in mobile.js while preserving other lines."""
    out_lines: List[str] = []
    for line in mobile_text.splitlines(keepends=True):
        ending = ""
        if line.endswith("\r\n"):
            core, ending = line[:-2], "\r\n"
        elif line.endswith("\n"):
            core, ending = line[:-1], "\n"
        else:
            core = line

        match = PREF_LINE_RE.match(core)
        if match and match.group(1) in overrides:
            key = match.group(1)
            out_lines.append(f'pref("{key}", {overrides[key]});{ending}')
        else:
            out_lines.append(line)
    return "".join(out_lines)


def strip_geckoview_bloat(gecko_fw_dir: str) -> List[str]:
    """Remove unused desktop/disabled subtrees from GeckoView.framework/Frameworks/."""
    fw_frameworks = os.path.join(gecko_fw_dir, "Frameworks")
    removed_rel: List[str] = []

    for rel_dir in GECKOVIEW_BLOAT_DIRS:
        target = os.path.join(fw_frameworks, *rel_dir.split("/"))
        if os.path.isdir(target):
            shutil.rmtree(target)
            removed_rel.append(f"Frameworks/{rel_dir}")

    for rel_file in GECKOVIEW_BLOAT_FILES:
        target = os.path.join(fw_frameworks, *rel_file.split("/"))
        if os.path.isfile(target):
            os.remove(target)
            removed_rel.append(f"Frameworks/{rel_file}")

    return removed_rel


def sanitize_chrome_manifest(manifest_path: str) -> int:
    """Remove manifest references pointing to stripped GeckoView manifests."""
    with open(manifest_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    kept: List[str] = []
    removed_count = 0
    for line in lines:
        parts = line.strip().split()
        if len(parts) >= 2 and parts[0] == "manifest" and parts[1] in REMOVED_MANIFEST_REFS:
            removed_count += 1
            continue
        kept.append(line)

    with open(manifest_path, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(kept)
    return removed_count


def update_code_resources(
    code_resources_path: str,
    framework_root: str,
    updated_rel_paths: Iterable[str],
    removed_prefixes: Iterable[str] = (),
) -> None:
    """Prune deleted entries and recalculate SHA-1/SHA-256 digests in CodeResources."""
    with open(code_resources_path, "rb") as f:
        cr = plistlib.load(f)

    files = cr.setdefault("files", {})
    files2 = cr.setdefault("files2", {})

    norm_removed = [p.replace("\\", "/").rstrip("/") for p in removed_prefixes]
    if norm_removed:
        def _is_removed(key: str) -> bool:
            return any(key == pref or key.startswith(pref + "/") for pref in norm_removed)

        for key in [k for k in files if _is_removed(k)]:
            del files[key]
        for key in [k for k in files2 if _is_removed(k)]:
            del files2[key]

    for rel_path in updated_rel_paths:
        norm_rel = rel_path.replace("\\", "/")
        abs_path = os.path.join(framework_root, norm_rel)
        with open(abs_path, "rb") as f:
            data = f.read()
        sha1_digest = hashlib.sha1(data).digest()
        sha256_digest = hashlib.sha256(data).digest()
        files[norm_rel] = sha1_digest
        files2[norm_rel] = {
            "hash": sha1_digest,
            "hash2": sha256_digest,
        }

    with open(code_resources_path, "wb") as f:
        plistlib.dump(cr, f, sort_keys=False)


def strip_bundle_bloat(
    app_dir: str,
    keep_lproj: Optional[Iterable[str]] = None,
) -> Tuple[bool, List[str]]:
    """Remove OpenIn.appex (keep Reynard Helper.appex) and unused root .lproj bundles."""
    keep = set(keep_lproj) if keep_lproj is not None else set(KEEP_LPROJ_DEFAULT)

    openin_path = os.path.join(app_dir, "PlugIns", "OpenIn.appex")
    removed_openin = False
    if os.path.isdir(openin_path):
        shutil.rmtree(openin_path)
        removed_openin = True

    removed_lproj: List[str] = []
    for entry in sorted(os.listdir(app_dir)):
        full = os.path.join(app_dir, entry)
        if entry.endswith(".lproj") and os.path.isdir(full) and entry not in keep:
            shutil.rmtree(full)
            removed_lproj.append(entry)

    return removed_openin, removed_lproj


def sanitize_postinst(postinst_path: str) -> None:
    """Remove dead OpenIn.appex lines from DEBIAN/postinst and ensure mode 0755."""
    with open(postinst_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    filtered: List[str] = []
    skip_next = False
    for line in lines:
        if skip_next:
            skip_next = False
            continue
        if "OpenIn.appex/OpenIn" in line:
            if line.rstrip().endswith("\\"):
                skip_next = True
            continue
        filtered.append(line)

    with open(postinst_path, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(filtered)
    os.chmod(postinst_path, 0o755)


def update_app_info_plist(
    plist_path: str,
    version: str,
    display_name: str = "Reynard Slim",
) -> None:
    """Update Reynard.app Info.plist display name and version while verifying ID/minOS."""
    with open(plist_path, "rb") as f:
        pl = plistlib.load(f)

    bundle_id = pl.get("CFBundleIdentifier")
    min_os = str(pl.get("MinimumOSVersion", ""))
    if bundle_id != "com.mcpengu1.Reynard":
        raise ValueError(f"Unexpected CFBundleIdentifier: {bundle_id!r}")
    if min_os != "12.0":
        raise ValueError(f"Unexpected MinimumOSVersion: {min_os!r}")

    pl["CFBundleDisplayName"] = display_name
    pl["CFBundleShortVersionString"] = version

    with open(plist_path, "wb") as f:
        plistlib.dump(pl, f, sort_keys=False)


def write_control_file(
    control_path: str,
    version: str,
    variant: str = "smooth",
    package_id: Optional[str] = None,
    display_name: Optional[str] = None,
) -> None:
    """Write DEBIAN/control metadata for Smooth or UltraLite Reynard package."""
    if variant not in VARIANT_DEFAULTS:
        raise ValueError(f"Unsupported variant {variant!r}; expected one of {list(VARIANT_DEFAULTS)}")

    defaults = VARIANT_DEFAULTS[variant]
    pkg = package_id or defaults["package_id"]
    name = display_name or defaults["display_name"]
    conflicts = defaults["conflicts"]
    replaces = defaults["replaces"]
    desc = defaults["description"]

    content = (
        f"Package: {pkg}\n"
        f"Name: {name}\n"
        f"Version: {version}\n"
        "Architecture: iphoneos-arm\n"
        "Depends: firmware (>= 12.0)\n"
        f"Conflicts: {conflicts}\n"
        f"Replaces: {replaces}\n"
        "Section: Networking\n"
        "Priority: optional\n"
        "Maintainer: trungduc22 (Reynard iOS 12 Slim)\n"
        "Author: MCPEngu1 / Minh Ton / trungduc22\n"
        "Homepage: https://github.com/trungduc22/ReynardSlim-iOS12\n"
        f"Description: {desc}\n"
    )
    with open(control_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    os.chmod(control_path, 0o644)


def _decode_version_32(val: int) -> str:
    return f"{val >> 16}.{(val >> 8) & 0xFF}.{val & 0xFF}"


def inspect_macho(binary_path: str) -> dict:
    """Inspect a 64-bit Mach-O binary for magic, minOS/SDK, and libswift_Concurrency."""
    with open(binary_path, "rb") as f:
        data = f.read()

    if len(data) < 32:
        raise ValueError(f"File too small to be Mach-O: {binary_path}")

    magic, _, _, _, ncmds, sizeofcmds, _, _ = struct.unpack("<8I", data[:32])
    if magic != MH_MAGIC_64:
        raise ValueError(f"Expected 64-bit Mach-O magic 0x{MH_MAGIC_64:x}, got 0x{magic:x} in {binary_path}")
    if 32 + sizeofcmds > len(data):
        raise ValueError(f"Truncated Mach-O load commands in {binary_path}")

    offset = 32
    minos = ""
    sdk = ""
    concurrency_cmds: List[Tuple[str, str]] = []

    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack("<2I", data[offset : offset + 8])
        if cmdsize < 8 or offset + cmdsize > len(data):
            raise ValueError(f"Invalid Mach-O load command size in {binary_path}")

        if cmd in (LC_LOAD_DYLIB, LC_LOAD_WEAK_DYLIB):
            name_offset = struct.unpack("<I", data[offset + 8 : offset + 12])[0]
            raw_name = data[offset + name_offset : offset + cmdsize].split(b"\x00", 1)[0]
            lib_name = raw_name.decode("utf-8", errors="replace")
            if "Concurrency" in lib_name:
                concurrency_cmds.append((hex(cmd), lib_name))
        elif cmd == LC_BUILD_VERSION:
            _, minos_raw, sdk_raw, _ = struct.unpack("<4I", data[offset + 8 : offset + 24])
            minos = _decode_version_32(minos_raw)
            sdk = _decode_version_32(sdk_raw)
        elif cmd == LC_VERSION_MIN_IPHONEOS:
            minos_raw, sdk_raw = struct.unpack("<2I", data[offset + 8 : offset + 16])
            minos = _decode_version_32(minos_raw)
            sdk = _decode_version_32(sdk_raw)

        offset += cmdsize

    return {
        "magic": magic,
        "minos": minos,
        "sdk": sdk,
        "concurrency": concurrency_cmds,
    }


def verify_macho_binaries(stage_dir: str) -> List[Tuple[str, dict]]:
    """Verify minOS=12.0.0 and libswift_Concurrency load command on all Reynard binaries."""
    targets = [
        "Applications/Reynard.app/Reynard",
        "Applications/Reynard.app/jb_ptrace_jit",
        "Applications/Reynard.app/PlugIns/Reynard Helper.appex/Reynard Helper",
        "usr/libexec/reynard_ptrace_jit",
    ]
    results: List[Tuple[str, dict]] = []
    for rel in targets:
        full = os.path.join(stage_dir, rel)
        info = inspect_macho(full)
        if info["minos"] != "12.0.0":
            raise AssertionError(f"{rel} expected minos=12.0.0, got {info['minos']!r}")
        if rel == "Applications/Reynard.app/Reynard":
            expected = ("0xc", "@rpath/libswift_Concurrency.dylib")
            if expected not in info["concurrency"]:
                raise AssertionError(
                    f"{rel} missing strong LC_LOAD_DYLIB {expected}, found {info['concurrency']}"
                )
        results.append((rel, info))
    return results


def build_reynard_slim(
    upstream_deb: str,
    out_deb: str,
    version: str,
    prefs_file: str,
    stage_dir: Optional[str] = None,
    compression: str = "xz",
    variant: str = "smooth",
    package_id: Optional[str] = None,
    display_name: Optional[str] = None,
) -> None:
    """Unpack upstream deb, apply Reynard Slim/UltraLite tuning & stripping, verify, and repack."""
    if compression not in ("xz", "gzip"):
        raise ValueError(f"Unsupported compression {compression!r}; use 'xz' or 'gzip' (never 'zstd' for iOS 12)")
    if variant not in VARIANT_DEFAULTS:
        raise ValueError(f"Unsupported variant {variant!r}; use 'smooth' or 'ultralite'")
    if not os.path.isfile(upstream_deb):
        raise FileNotFoundError(f"Upstream .deb not found: {upstream_deb}")
    if not os.path.isfile(prefs_file):
        raise FileNotFoundError(f"Prefs JS file not found: {prefs_file}")

    resolved_display_name = display_name or VARIANT_DEFAULTS[variant]["display_name"]

    with open(prefs_file, "r", encoding="utf-8") as f:
        slim_prefs_text = f.read()
    overrides = parse_prefs(slim_prefs_text)
    if not overrides:
        raise ValueError(f"No prefs parsed from {prefs_file}")

    owned_temp = False
    if stage_dir is None:
        stage_dir = tempfile.mkdtemp(prefix="reynard_slim_")
        owned_temp = True
    else:
        shutil.rmtree(stage_dir, ignore_errors=True)
        os.makedirs(stage_dir, exist_ok=True)

    try:
        subprocess.run(["dpkg-deb", "-R", upstream_deb, stage_dir], check=True)

        app_dir = os.path.join(stage_dir, "Applications", "Reynard.app")
        removed_openin, removed_lproj = strip_bundle_bloat(app_dir)
        print(
            f"Stripped OpenIn.appex={removed_openin}; "
            f"removed {len(removed_lproj)} unused .lproj bundles"
        )

        helper_bin = os.path.join(app_dir, "PlugIns", "Reynard Helper.appex", "Reynard Helper")
        if not os.path.isfile(helper_bin):
            raise FileNotFoundError(f"Missing Reynard Helper binary: {helper_bin}")

        gecko_fw = os.path.join(app_dir, "Frameworks", "GeckoView.framework")
        removed_gv = strip_geckoview_bloat(gecko_fw)
        chrome_manifest_path = os.path.join(gecko_fw, "Frameworks", "chrome.manifest")
        removed_manifest_refs = sanitize_chrome_manifest(chrome_manifest_path)
        print(
            f"Stripped {len(removed_gv)} GeckoView bloat entries; "
            f"pruned {removed_manifest_refs} chrome.manifest references"
        )

        pref_dir = os.path.join(gecko_fw, "Frameworks", "defaults", "pref")
        mobile_js_path = os.path.join(pref_dir, "mobile.js")
        slim_js_path = os.path.join(pref_dir, "zz-reynard-slim-1gb.js")

        with open(mobile_js_path, "r", encoding="utf-8") as f:
            mobile_text = f.read()
        patched_mobile = patch_mobile_js(mobile_text, overrides)
        with open(mobile_js_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(patched_mobile)
        with open(slim_js_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(slim_prefs_text)

        code_resources_path = os.path.join(gecko_fw, "_CodeSignature", "CodeResources")
        update_code_resources(
            code_resources_path,
            gecko_fw,
            [
                "Frameworks/chrome.manifest",
                "Frameworks/defaults/pref/mobile.js",
                "Frameworks/defaults/pref/zz-reynard-slim-1gb.js",
            ],
            removed_prefixes=removed_gv,
        )

        update_app_info_plist(
            os.path.join(app_dir, "Info.plist"),
            version,
            display_name=resolved_display_name,
        )
        write_control_file(
            os.path.join(stage_dir, "DEBIAN", "control"),
            version=version,
            variant=variant,
            package_id=package_id,
            display_name=resolved_display_name,
        )
        sanitize_postinst(os.path.join(stage_dir, "DEBIAN", "postinst"))

        macho_results = verify_macho_binaries(stage_dir)
        for rel, info in macho_results:
            print(
                f"BIN_CHECK {rel}: magic=0x{info['magic']:x} "
                f"minos={info['minos']} sdk={info['sdk']} conc={info['concurrency']}"
            )

        out_parent = os.path.dirname(os.path.abspath(out_deb))
        os.makedirs(out_parent, exist_ok=True)
        tmp_deb = out_deb + ".tmp"
        if os.path.exists(tmp_deb):
            os.remove(tmp_deb)

        subprocess.run(
            ["dpkg-deb", f"-Z{compression}", "--root-owner-group", "-b", stage_dir, tmp_deb],
            check=True,
        )
        os.replace(tmp_deb, out_deb)

        ar_list = subprocess.check_output(["ar", "t", out_deb], text=True).splitlines()
        print("DEB archive members:", ar_list)
        if any(m.endswith(".zst") for m in ar_list):
            raise AssertionError(f"iOS 12 incompatible .zst member detected in {out_deb}: {ar_list}")

        print("=== Final dpkg-deb -I ===")
        subprocess.run(["dpkg-deb", "-I", out_deb], check=True)
        size_mb = os.path.getsize(out_deb) / (1024 * 1024)
        print(f"REYNARD_SLIM_OK variant={variant} version={version} size={size_mb:.2f}MB out={out_deb}")
    finally:
        if owned_temp:
            shutil.rmtree(stage_dir, ignore_errors=True)


def main() -> None:
    repo_root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="Build Reynard Slim/UltraLite .deb for iOS 12 (1 GB RAM)")
    parser.add_argument(
        "--upstream-deb",
        default=str(repo_root / "upstream" / "Reynard-0.23.1-iOS12-upstream.deb"),
        help="Path to upstream MCPEngu Reynard .deb",
    )
    parser.add_argument(
        "--out-deb",
        default=str(repo_root / "dist" / "Reynard-Slim-0.23.1-slim3-iOS12.deb"),
        help="Output .deb path",
    )
    parser.add_argument(
        "--version",
        default="0.23.1-slim3",
        help="Debian package and Info.plist CFBundleShortVersionString version",
    )
    parser.add_argument(
        "--prefs-file",
        default=None,
        help="Path to Gecko prefs JS file (defaults based on --variant)",
    )
    parser.add_argument(
        "--variant",
        default="smooth",
        choices=["smooth", "ultralite"],
        help="Package variant: 'smooth' (with uBlock/extensions) or 'ultralite' (DNS ad-block RAM saver)",
    )
    parser.add_argument(
        "--package-id",
        default=None,
        help="Optional Debian Package ID override",
    )
    parser.add_argument(
        "--display-name",
        default=None,
        help="Optional app display name / Debian Name override",
    )
    parser.add_argument(
        "--stage-dir",
        default=None,
        help="Optional working stage directory (uses temporary dir if omitted)",
    )
    parser.add_argument(
        "--compression",
        default="xz",
        choices=["xz", "gzip"],
        help="dpkg-deb compression format (xz or gzip; zstd is unsupported on iOS 12)",
    )
    args = parser.parse_args()

    prefs_file = args.prefs_file
    if prefs_file is None:
        default_name = (
            "zz-reynard-ultralite-1gb.js" if args.variant == "ultralite" else "zz-reynard-slim-1gb.js"
        )
        prefs_file = str(repo_root / "prefs" / default_name)

    build_reynard_slim(
        upstream_deb=args.upstream_deb,
        out_deb=args.out_deb,
        version=args.version,
        prefs_file=prefs_file,
        stage_dir=args.stage_dir,
        compression=args.compression,
        variant=args.variant,
        package_id=args.package_id,
        display_name=args.display_name,
    )


if __name__ == "__main__":
    main()
