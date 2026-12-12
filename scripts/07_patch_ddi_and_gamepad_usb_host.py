#!/usr/bin/env python3
"""
Patch 07: Dual Directional Input (DDI) voll aktivieren +
          Gamepad USB Host statt Keyboard Host erzwingen.

Kompatibel mit Patch 05 (05_prune_addons.py) und Patch 06 (06_patch_p1_p2_side_swap.py).
Steuerung ueber Umgebungsvariablen aus _build-core.yml:
  BOARD_CONFIG / TARGET_BOARD  Ziel-Board-Ordner in configs/ (z. B. Haute42COSMOX, FlatboxRev4)
  ENABLE_USB_PERIPHERAL        1 (Standard) -> aktiviert USB Host Peripherie-Default
  USB_HOST_DP_PIN              Optional: ueberschreibt USB_PERIPHERAL_PIN_DPLUS nur wenn gesetzt
  USB_HOST_5V_PIN              Optional: ueberschreibt USB_PERIPHERAL_PIN_5V nur wenn gesetzt
  DDI_DPAD_MODE                Optional: ueberschreibt DUAL_DIRECTIONAL_DPAD_MODE nur wenn gesetzt
  DDI_COMBINE_MODE             Optional: ueberschreibt DUAL_DIRECTIONAL_COMBINE_MODE nur wenn gesetzt
  DDI_FOUR_WAY_MODE            Optional: 0 oder 1 (leer = Header-Default behalten)
  DISABLE_KEYBOARD_HOST_CPP    1 (Standard) -> deaktiviert KeyboardHostAddon in Core 0/Core 1
"""

import os
import re
import sys
from pathlib import Path

ROOT = Path(".").resolve()

BOARD_CONFIG = (
    os.environ.get("BOARD_CONFIG", "").strip()
    or os.environ.get("TARGET_BOARD", "").strip()
)
ENABLE_USB_PERIPHERAL = os.environ.get("ENABLE_USB_PERIPHERAL", "1").strip().lower() in ("1", "true", "yes", "on")
USB_HOST_DP_PIN = os.environ.get("USB_HOST_DP_PIN", "").strip()
USB_HOST_5V_PIN = os.environ.get("USB_HOST_5V_PIN", "").strip()
DDI_DPAD_MODE = os.environ.get("DDI_DPAD_MODE", "").strip()
DDI_COMBINE_MODE = os.environ.get("DDI_COMBINE_MODE", "").strip()
DDI_FOUR_WAY_MODE = os.environ.get("DDI_FOUR_WAY_MODE", "").strip()
DISABLE_KEYBOARD_HOST_CPP = os.environ.get("DISABLE_KEYBOARD_HOST_CPP", "1").strip().lower() in ("1", "true", "yes", "on")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8", newline="\n")


def detect_header_symbols(header_rel: str, fallback_macro: str, fallback_class: str):
    """Liest das exakte *_ENABLED Makro und den Klassennamen direkt aus dem Header."""
    p = ROOT / header_rel
    if not p.exists():
        print(f"[FEHLER] Header fehlt: {header_rel}")
        sys.exit(1)
    text = read_text(p)

    macro_match = re.search(r"#ifndef\s+([A-Z0-9_]+ENABLED)\b", text)
    if not macro_match:
        macro_match = re.search(r"#define\s+([A-Z0-9_]+ENABLED)\b", text)
    macro = macro_match.group(1) if macro_match else fallback_macro

    class_match = re.search(r"class\s+([A-Za-z0-9_]+)\s*:\s*public\s+(?:GP|USB)Addon\b", text)
    cls = class_match.group(1) if class_match else fallback_class

    print(f"[INFO] {header_rel}: Makro={macro}, Klasse={cls}")
    return macro, cls


def patch_header_default(header_rel: str, macro: str, value: str) -> None:
    """Setzt den Fallback-Default (#ifndef MACRO -> #define MACRO <value>) im Add-on-Header."""
    p = ROOT / header_rel
    text = read_text(p)
    pattern = re.compile(
        rf"(#ifndef\s+{re.escape(macro)}\s*\r?\n\s*#define\s+{re.escape(macro)}\s+)([^\r\n/]+)"
    )
    new_text, count = pattern.subn(rf"\g<1>{value}", text, count=1)
    if count > 0:
        write_text(p, new_text)
        print(f"[OK] {header_rel}: Default {macro} -> {value}")
    else:
        print(f"[WARN] {header_rel}: Kein #ifndef-Block fuer {macro} gefunden (uebersprungen)")


def upsert_board_define(text: str, macro: str, value: str) -> str:
    pattern = re.compile(rf"^(\s*#define\s+{re.escape(macro)}\s+)([^\r\n/]+)", re.MULTILINE)
    if pattern.search(text):
        return pattern.sub(rf"\g<1>{value}", text)
    return text


def patch_board_config(ddi_macro: str, gusb_macro: str, kb_macro: str) -> None:
    if not BOARD_CONFIG:
        print("[INFO] Kein BOARD_CONFIG/TARGET_BOARD gesetzt -> BoardConfig.h uebersprungen")
        return

    bc_path = ROOT / "configs" / BOARD_CONFIG / "BoardConfig.h"
    if not bc_path.exists():
        print(f"[FEHLER] BoardConfig.h nicht gefunden: {bc_path}")
        sys.exit(1)

    text = read_text(bc_path)

    # Idempotenz: alten Patch-07-Block entfernen
    text = re.sub(
        r"\n?// === PATCH 07 START ===.*?// === PATCH 07 END ===\n?",
        "\n",
        text,
        flags=re.DOTALL,
    )

    desired = [
        (ddi_macro, "1"),
        (gusb_macro, "1"),
        (kb_macro, "0"),
    ]
    if ENABLE_USB_PERIPHERAL:
        desired.append(("USB_PERIPHERAL_ENABLED", "1"))
    if USB_HOST_DP_PIN:
        desired.append(("USB_PERIPHERAL_PIN_DPLUS", USB_HOST_DP_PIN))
    if USB_HOST_5V_PIN:
        desired.append(("USB_PERIPHERAL_PIN_5V", USB_HOST_5V_PIN))
    if DDI_DPAD_MODE:
        desired.append(("DUAL_DIRECTIONAL_DPAD_MODE", DDI_DPAD_MODE))
    if DDI_COMBINE_MODE:
        desired.append(("DUAL_DIRECTIONAL_COMBINE_MODE", DDI_COMBINE_MODE))
    if DDI_FOUR_WAY_MODE in ("0", "1"):
        desired.append(("DUAL_DIRECTIONAL_FOUR_WAY_MODE", DDI_FOUR_WAY_MODE))

    missing_lines = []
    for macro, val in desired:
        pattern = re.compile(rf"^\s*#define\s+{re.escape(macro)}\b", re.MULTILINE)
        if pattern.search(text):
            text = upsert_board_define(text, macro, val)
        else:
            missing_lines.append(f"#define {macro} {val}")

    if missing_lines:
        block = (
            "\n// === PATCH 07 START ===\n"
            + "\n".join(missing_lines)
            + "\n// === PATCH 07 END ===\n"
        )
        endif_matches = list(re.finditer(r"^\s*#endif\b", text, re.MULTILINE))
        if endif_matches:
            pos = endif_matches[-1].start()
            text = text[:pos] + block + "\n" + text[pos:]
        else:
            text = text.rstrip() + "\n" + block

    write_text(bc_path, text)
    print(f"[OK] BoardConfig gepatcht: {bc_path}")


def patch_option_enabled_in_config_utils(text: str, field_regex: str, value_expr: str) -> tuple[str, int]:
    """Patcht sowohl INIT_UNSET_PROPERTY(..., enabled, X) als auch field.enabled = X;."""
    total = 0

    # 1) INIT_UNSET_PROPERTY(addonOptions.<field>, enabled, <old>);
    p_macro = re.compile(
        rf"(INIT_UNSET_PROPERTY\s*\(\s*[^,\n]*\b{field_regex}\b\s*,\s*enabled\s*,\s*)([^)\n]+)(\))"
    )
    text, c1 = p_macro.subn(rf"\g<1>{value_expr}\g<3>", text)
    total += c1

    # 2) <field>.enabled = <old>;
    p_assign = re.compile(
        rf"(\b{field_regex}\.enabled\s*=\s*)([^;\n]+)(;)"
    )
    text, c2 = p_assign.subn(rf"\g<1>{value_expr}\g<3>", text)
    total += c2

    return text, total


def patch_config_utils(ddi_macro: str, gusb_macro: str) -> None:
    p = ROOT / "src" / "config_utils.cpp"
    if not p.exists():
        print("[FEHLER] src/config_utils.cpp nicht gefunden!")
        sys.exit(1)

    text = read_text(p)

    # 1. DDI pruefen & auf aktiv setzen
    if not re.search(r"^(?!\s*//).*\bdualDirectionalOptions\b", text, re.MULTILINE):
        print("[FEHLER] dualDirectionalOptions fehlt in src/config_utils.cpp!")
        sys.exit(1)
    text, c_ddi = patch_option_enabled_in_config_utils(text, r"dualDirectionalOptions", ddi_macro)
    print(f"[OK] src/config_utils.cpp: dualDirectionalOptions.enabled -> {ddi_macro} (Treffer: {c_ddi})")

    # 2. Gamepad USB Host pruefen & auf aktiv setzen
    if not re.search(r"^(?!\s*//).*\b[Gg]amepad[Uu][Ss][Bb][Hh]ostOptions\b", text, re.MULTILINE):
        print("[FEHLER] gamepadUSBHostOptions fehlt in src/config_utils.cpp!")
        sys.exit(1)
    text, c_gusb = patch_option_enabled_in_config_utils(text, r"[Gg]amepad[Uu][Ss][Bb][Hh]ostOptions", gusb_macro)
    print(f"[OK] src/config_utils.cpp: gamepadUSBHostOptions.enabled -> {gusb_macro} (Treffer: {c_gusb})")

    # 3. USB Host Peripherie-Block aktivieren (falls vorhanden)
    if ENABLE_USB_PERIPHERAL:
        text, c_usb = patch_option_enabled_in_config_utils(text, r"blockUSB", "USB_PERIPHERAL_ENABLED")
        if c_usb > 0:
            print(f"[OK] src/config_utils.cpp: peripheralOptions.blockUSB.enabled -> USB_PERIPHERAL_ENABLED (Treffer: {c_usb})")

    # 4. Keyboard Host hart deaktivieren (falls nicht schon durch Patch 05 entfernt)
    if re.search(r"^(?!\s*//).*\bkeyboardHostOptions\b", text, re.MULTILINE):
        text, c_kb = patch_option_enabled_in_config_utils(text, r"keyboardHostOptions", "false")
        print(f"[OK] src/config_utils.cpp: keyboardHostOptions.enabled -> false (Treffer: {c_kb})")
    else:
        print("[OK] src/config_utils.cpp: keyboardHostOptions bereits durch Patch 05 gestrippt")

    write_text(p, text)


def patch_core_addon_registration(ddi_cls: str, gusb_cls: str, kb_cls: str) -> None:
    """Prueft und patcht Add-on-Registrierung in src/gp2040.cpp (Core 0) UND src/gp2040aux.cpp (Core 1)."""
    targets = [ROOT / "src" / "gp2040.cpp", ROOT / "src" / "gp2040aux.cpp"]
    existing_targets = [t for t in targets if t.exists()]
    if not existing_targets:
        print("[FEHLER] Weder src/gp2040.cpp noch src/gp2040aux.cpp gefunden!")
        sys.exit(1)

    contents = {t: read_text(t) for t in existing_targets}

    # 1. Pflicht-Add-ons: DDI + GamepadUSBHost muessen in Core 0 oder Core 1 aktiv geladen werden
    for cls, label in [(ddi_cls, "DDI"), (gusb_cls, "Gamepad USB Host")]:
        active_re = re.compile(
            rf"^\s*addons\.Load(?:USB)?Addon\s*\(\s*new\s+{re.escape(cls)}\s*\([^)]*\)[^;]*;",
            re.MULTILINE,
        )
        commented_re = re.compile(
            rf"^(\s*)//\s*(?:\[[^\]]*\]\s*)?(addons\.Load(?:USB)?Addon\s*\(\s*new\s+{re.escape(cls)}\s*\([^)]*\)[^;]*;)",
            re.MULTILINE,
        )
        found = False
        for t in existing_targets:
            txt = contents[t]
            if active_re.search(txt):
                print(f"[OK] {t.relative_to(ROOT)}: {label} ({cls}) ist aktiv registriert")
                found = True
                break
            if commented_re.search(txt):
                contents[t] = commented_re.sub(r"\1\2", txt)
                print(f"[OK] {t.relative_to(ROOT)}: Auskommentiertes {label} ({cls}) reaktiviert")
                found = True
                break
        if not found:
            print(f"[FEHLER] {label} ({cls}) in keiner Core-Datei (gp2040.cpp / gp2040aux.cpp) gefunden!")
            sys.exit(1)

    # 2. KeyboardHostAddon in Core 0 / Core 1 deaktivieren (falls nicht schon durch Patch 05 entfernt)
    if DISABLE_KEYBOARD_HOST_CPP:
        kb_re = re.compile(
            rf"^(\s*)(addons\.Load(?:USB)?Addon\s*\(\s*new\s+{re.escape(kb_cls)}\s*\([^)]*\)[^;]*;)",
            re.MULTILINE,
        )
        kb_disabled = False
        for t in existing_targets:
            txt = contents[t]
            if kb_re.search(txt):
                contents[t] = kb_re.sub(r"\1// [PATCH 07: ersetzt durch GamepadUSBHost] \2", txt)
                print(f"[OK] {t.relative_to(ROOT)}: {kb_cls} deaktiviert")
                kb_disabled = True
        if not kb_disabled:
            print(f"[OK] Core 0/1: {kb_cls} bereits deaktiviert oder durch Patch 05 entfernt")

    for t, txt in contents.items():
        write_text(t, txt)


def verify_build_and_webconfig() -> None:
    # 1. CMakeLists.txt pruefen
    cmake = read_text(ROOT / "CMakeLists.txt")
    required_sources = [
        "src/addons/dualdirectional.cpp",
        "src/addons/gamepad_usb_host.cpp",
    ]
    if (ROOT / "src" / "addons" / "gamepad_usb_host_listener.cpp").exists():
        required_sources.append("src/addons/gamepad_usb_host_listener.cpp")

    for src_file in required_sources:
        if not re.search(rf"^\s*{re.escape(src_file)}\b", cmake, re.MULTILINE):
            print(f"[FEHLER] {src_file} fehlt oder ist auskommentiert in CMakeLists.txt!")
            sys.exit(1)
    print("[OK] CMakeLists.txt: Alle DDI- und Gamepad-USB-Host-Quelldateien sind aktiv")

    # 2. proto/config.proto pruefen (uncommented!)
    proto_path = ROOT / "proto" / "config.proto"
    if proto_path.exists():
        proto = read_text(proto_path)
        if not re.search(r"^(?!\s*//).*\bdualDirectionalOptions\b", proto, re.MULTILINE):
            print("[FEHLER] dualDirectionalOptions fehlt oder ist auskommentiert in proto/config.proto!")
            sys.exit(1)
        if not re.search(r"^(?!\s*//).*\b[Gg]amepad[Uu][Ss][Bb][Hh]ostOptions\b", proto, re.MULTILINE):
            print("[FEHLER] gamepadUSBHostOptions fehlt oder ist auskommentiert in proto/config.proto!")
            sys.exit(1)
        print("[OK] proto/config.proto: DDI- und Gamepad-USB-Host-Felder intakt")

    # 3. src/webconfig.cpp pruefen
    web_path = ROOT / "src" / "webconfig.cpp"
    if web_path.exists():
        web = read_text(web_path)
        if not re.search(r"^(?!\s*//).*\bdualDirectionalOptions\b", web, re.MULTILINE):
            print("[FEHLER] dualDirectionalOptions fehlt in src/webconfig.cpp!")
            sys.exit(1)
        if not re.search(r"^(?!\s*//).*\b[Gg]amepad[Uu][Ss][Bb][Hh]ostOptions\b", web, re.MULTILINE):
            print("[FEHLER] gamepadUSBHostOptions fehlt in src/webconfig.cpp!")
            sys.exit(1)
        print("[OK] src/webconfig.cpp: DDI- und Gamepad-USB-Host-API-Handler intakt")


def main() -> None:
    print(f"=== Patch 07: DDI + Gamepad USB Host (Board: {BOARD_CONFIG or 'alle Defaults'}) ===")
    ddi_macro, ddi_cls = detect_header_symbols(
        "headers/addons/dualdirectional.h", "DUAL_DIRECTIONAL_ENABLED", "DualDirectionalInput"
    )
    gusb_macro, gusb_cls = detect_header_symbols(
        "headers/addons/gamepad_usb_host.h", "GAMEPAD_USB_HOST_ENABLED", "GamepadUSBHostAddon"
    )
    kb_macro, kb_cls = detect_header_symbols(
        "headers/addons/keyboard_host.h", "KEYBOARD_HOST_ENABLED", "KeyboardHostAddon"
    )

    patch_header_default("headers/addons/dualdirectional.h", ddi_macro, "1")
    patch_header_default("headers/addons/gamepad_usb_host.h", gusb_macro, "1")
    patch_header_default("headers/addons/keyboard_host.h", kb_macro, "0")

    patch_board_config(ddi_macro, gusb_macro, kb_macro)
    patch_config_utils(ddi_macro, gusb_macro)
    patch_core_addon_registration(ddi_cls, gusb_cls, kb_cls)
    verify_build_and_webconfig()
    print("=== Patch 07 erfolgreich abgeschlossen ===")


if __name__ == "__main__":
    main()
