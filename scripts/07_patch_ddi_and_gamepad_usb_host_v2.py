#!/usr/bin/env python3
"""
Patch 07 (v2): Dual Directional Input (DDI) voll aktivieren +
               Gamepad USB Host statt Keyboard Host erzwingen.

Kompatibel mit GP2040-CE Core 0 (src/gp2040.cpp), Core 1 (src/gp2040aux.cpp),
INIT_UNSET_PROPERTY(...) in src/config_utils.cpp und Patch 05 (05_prune_addons.py).

Steuerbar ueber Umgebungsvariablen:
  BOARD_CONFIG / TARGET_BOARD  Ziel-Board aus configs/ (z. B. Haute42COSMOX, FlatboxRev4)
  DDI_DPAD_MODE                Optionaler Override (leer = GP2040-CE Default behalten)
  DDI_COMBINE_MODE             Optionaler Override (leer = GP2040-CE Default behalten)
  DDI_FOUR_WAY_MODE            Optionaler Override: 0 oder 1 (leer = Default behalten)
  ENABLE_USB_PERIPHERAL        1 (Standard) -> aktiviert USB_PERIPHERAL_ENABLED
  USB_HOST_DP_PIN              Optionaler Override fuer USB_PERIPHERAL_PIN_DPLUS
  USB_HOST_5V_PIN              Optionaler Override fuer USB_PERIPHERAL_PIN_5V
  USB_HOST_PIN_ORDER           Optionaler Override fuer USB_PERIPHERAL_PIN_ORDER (0/1)
  DISABLE_KEYBOARD_HOST_CPP    1 (Standard) -> deaktiviert KeyboardHostAddon in Core 0/1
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
DDI_DPAD_MODE = os.environ.get("DDI_DPAD_MODE", "").strip()
DDI_COMBINE_MODE = os.environ.get("DDI_COMBINE_MODE", "").strip()
DDI_FOUR_WAY_MODE = os.environ.get("DDI_FOUR_WAY_MODE", "").strip()
ENABLE_USB_PERIPHERAL = os.environ.get("ENABLE_USB_PERIPHERAL", "1").strip().lower() in ("1", "true", "yes")
USB_HOST_DP_PIN = os.environ.get("USB_HOST_DP_PIN", "").strip()
USB_HOST_5V_PIN = os.environ.get("USB_HOST_5V_PIN", "").strip()
USB_HOST_PIN_ORDER = os.environ.get("USB_HOST_PIN_ORDER", "").strip()
DISABLE_KEYBOARD_HOST_CPP = os.environ.get("DISABLE_KEYBOARD_HOST_CPP", "1").strip().lower() in ("1", "true", "yes")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8", newline="\n")


def detect_header_symbols(header_rel: str, fallback_macro: str, fallback_class: str, required: bool = True):
    """Erkennt das exakte *_ENABLED Makro und den Klassennamen direkt aus dem Header."""
    p = ROOT / header_rel
    if not p.exists():
        if required:
            print(f"[FEHLER] Pflicht-Header fehlt: {header_rel}")
            sys.exit(1)
        print(f"[INFO] Optionaler Header nicht vorhanden: {header_rel} (Fallback aktiv)")
        return fallback_macro, fallback_class

    text = read_text(p)

    macro_match = re.search(r"#ifndef\s+([A-Z0-9_]+ENABLED)\b", text)
    if not macro_match:
        macro_match = re.search(r"#define\s+([A-Z0-9_]+ENABLED)\b", text)
    macro = macro_match.group(1) if macro_match else fallback_macro

    class_match = re.search(r"class\s+([A-Za-z0-9_]+)\s*:\s*public\s+(?:GPAddon|USBAddon)", text)
    cls = class_match.group(1) if class_match else fallback_class

    print(f"[INFO] {header_rel}: Makro={macro}, Klasse={cls}")
    return macro, cls


def patch_header_default(header_rel: str, macro: str, value: str) -> None:
    """Setzt den Fallback-Default (#ifndef MACRO -> #define MACRO <value>) im Add-on-Header."""
    p = ROOT / header_rel
    if not p.exists():
        return
    text = read_text(p)
    pattern = re.compile(
        rf"(#ifndef\s+{re.escape(macro)}\s*\r?\n\s*#define\s+{re.escape(macro)}[ \t]+)([^/\r\n]+)"
    )
    new_text, count = pattern.subn(rf"\g<1>{value}", text, count=1)
    if count > 0:
        write_text(p, new_text)
        print(f"[OK] {header_rel}: Default {macro} -> {value}")
    else:
        print(f"[INFO] {header_rel}: Kein #ifndef-Block fuer {macro} gefunden (BoardConfig uebernimmt)")


def upsert_board_define(text: str, macro: str, value: str) -> str:
    """Aktualisiert ein vorhandenes #define ohne Zeilenkommentare zu zerstoeren."""
    pattern = re.compile(
        rf"^([ \t]*#define[ \t]+{re.escape(macro)}[ \t]+)([^/\r\n]+?)([ \t]*(?://.*|/\*.*\*/)?)$",
        re.MULTILINE,
    )
    if pattern.search(text):
        return pattern.sub(rf"\g<1>{value}\g<3>", text)
    return text


def patch_board_config(ddi_macro: str, gusb_macro: str, kb_macro: str) -> None:
    if not BOARD_CONFIG:
        print("[INFO] BOARD_CONFIG/TARGET_BOARD nicht gesetzt -> nur Header & Core-Dateien gepatcht")
        return

    bc_path = ROOT / "configs" / BOARD_CONFIG / "BoardConfig.h"
    if not bc_path.exists():
        print(f"[FEHLER] BoardConfig.h nicht gefunden: {bc_path}")
        sys.exit(1)

    text = read_text(bc_path)

    # Vorhandenen Patch-07-Block fuer saubere Idempotenz entfernen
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
    if USB_HOST_PIN_ORDER:
        desired.append(("USB_PERIPHERAL_PIN_ORDER", USB_HOST_PIN_ORDER))
    if DDI_DPAD_MODE:
        desired.append(("DUAL_DIRECTIONAL_DPAD_MODE", DDI_DPAD_MODE))
    if DDI_COMBINE_MODE:
        desired.append(("DUAL_DIRECTIONAL_COMBINE_MODE", DDI_COMBINE_MODE))
    if DDI_FOUR_WAY_MODE in ("0", "1"):
        desired.append(("DUAL_DIRECTIONAL_FOUR_WAY_MODE", DDI_FOUR_WAY_MODE))

    missing_lines = []
    for macro, val in desired:
        exists_re = re.compile(rf"^[ \t]*#define[ \t]+{re.escape(macro)}\b", re.MULTILINE)
        if exists_re.search(text):
            text = upsert_board_define(text, macro, val)
        else:
            missing_lines.append(f"#define {macro} {val}")

    if missing_lines:
        block = (
            "\n// === PATCH 07 START ===\n"
            + "\n".join(missing_lines)
            + "\n// === PATCH 07 END ===\n"
        )
        endif_matches = list(re.finditer(r"^[ \t]*#endif\b", text, re.MULTILINE))
        if endif_matches:
            pos = endif_matches[-1].start()
            text = text[:pos] + block + "\n" + text[pos:]
        else:
            text = text.rstrip() + "\n" + block

    write_text(bc_path, text)
    print(f"[OK] BoardConfig gepatcht: {bc_path}")


def patch_enabled_in_config_utils(text: str, field_pattern: str, value: str) -> tuple[str, int]:
    """
    Patcht sowohl INIT_UNSET_PROPERTY(<...field...>, enabled, <val>)
    als auch <...field...>.enabled = <val>; (ueberspringt auskommentierte Zeilen).
    """
    total = 0

    # Variante 1: INIT_UNSET_PROPERTY(addonOptions.dualDirectionalOptions, enabled, OLD)
    init_re = re.compile(
        rf"^([ \t]*INIT_UNSET_PROPERTY\s*\([^\n]*\b{field_pattern}\b[^,]*,\s*enabled\s*,\s*)([^)\r\n]+)(\))",
        re.MULTILINE | re.IGNORECASE,
    )
    text, c1 = init_re.subn(rf"\g<1>{value}\g<3>", text)
    total += c1

    # Variante 2: addonOptions.dualDirectionalOptions.enabled = OLD;
    assign_re = re.compile(
        rf"^([ \t]*(?!//)[^\n]*\b{field_pattern}\.enabled\s*=\s*)([^;\r\n]+)(;)",
        re.MULTILINE | re.IGNORECASE,
    )
    text, c2 = assign_re.subn(rf"\g<1>{value}\g<3>", text)
    total += c2

    return text, total


def has_active_token(text: str, token_pattern: str) -> bool:
    """Prueft, ob ein Symbol ausserhalb von //-Kommentaren vorkommt."""
    rx = re.compile(token_pattern, re.IGNORECASE)
    for line in text.splitlines():
        code_part = line.split("//", 1)[0]
        if rx.search(code_part):
            return True
    return False


def patch_config_utils(ddi_macro: str, gusb_macro: str, kb_macro: str) -> None:
    p = ROOT / "src" / "config_utils.cpp"
    if not p.exists():
        print("[FEHLER] src/config_utils.cpp nicht gefunden!")
        sys.exit(1)

    text = read_text(p)

    # 1. DDI pruefen & aktivieren
    if not has_active_token(text, r"\bdualDirectionalOptions\b"):
        print("[FEHLER] dualDirectionalOptions fehlt oder ist auskommentiert in src/config_utils.cpp!")
        sys.exit(1)
    text, c_ddi = patch_enabled_in_config_utils(text, r"dualDirectionalOptions", ddi_macro)
    print(f"[OK] src/config_utils.cpp: dualDirectionalOptions.enabled -> {ddi_macro} (Treffer: {c_ddi})")

    # 2. Gamepad USB Host pruefen & aktivieren
    if not has_active_token(text, r"\bgamepadUSBHostOptions\b"):
        print("[FEHLER] gamepadUSBHostOptions fehlt oder ist auskommentiert in src/config_utils.cpp!")
        sys.exit(1)
    text, c_gusb = patch_enabled_in_config_utils(text, r"gamepadUSBHostOptions", gusb_macro)
    print(f"[OK] src/config_utils.cpp: gamepadUSBHostOptions.enabled -> {gusb_macro} (Treffer: {c_gusb})")

    # 3. USB-Peripheral-Block sicherstellen
    if ENABLE_USB_PERIPHERAL and has_active_token(text, r"\bblockUSB\b"):
        text, c_usb = patch_enabled_in_config_utils(text, r"blockUSB", "USB_PERIPHERAL_ENABLED")
        print(f"[OK] src/config_utils.cpp: blockUSB.enabled -> USB_PERIPHERAL_ENABLED (Treffer: {c_usb})")

    # 4. Keyboard Host deaktivieren (falls nicht bereits durch Patch 05 gestrippt)
    if has_active_token(text, r"\bkeyboardHostOptions\b"):
        text, c_kb = patch_enabled_in_config_utils(text, r"keyboardHostOptions", "false")
        print(f"[OK] src/config_utils.cpp: keyboardHostOptions.enabled -> false (Treffer: {c_kb})")
    else:
        print("[OK] src/config_utils.cpp: keyboardHostOptions bereits vollstaendig durch Patch 05 entfernt")

    write_text(p, text)


def patch_addon_registration(ddi_cls: str, gusb_cls: str, kb_cls: str) -> None:
    """
    Prueft & patcht Core 0 (src/gp2040.cpp) und Core 1 (src/gp2040aux.cpp).
    USB-Host-Add-ons (GamepadUSBHostAddon / KeyboardHostAddon) liegen auf Core 1!
    """
    targets = [p for p in (ROOT / "src" / "gp2040.cpp", ROOT / "src" / "gp2040aux.cpp") if p.exists()]
    if not targets:
        print("[FEHLER] Weder src/gp2040.cpp noch src/gp2040aux.cpp gefunden!")
        sys.exit(1)

    contents = {p: read_text(p) for p in targets}

    # 1. Pflicht-Add-ons (DDI & Gamepad USB Host) muessen aktiv geladen werden
    for cls, label in [(ddi_cls, "DDI"), (gusb_cls, "Gamepad USB Host")]:
        active_re = re.compile(
            rf"^[ \t]*addons\.Load(?:USB)?Addon\s*\(\s*new\s+{re.escape(cls)}\s*\([^)]*\)[^\n;]*;",
            re.MULTILINE,
        )
        commented_re = re.compile(
            rf"^([ \t]*)//[^\n]*?(addons\.Load(?:USB)?Addon\s*\(\s*new\s+{re.escape(cls)}\s*\([^)]*\)[^\n;]*;)",
            re.MULTILINE,
        )

        found_active = False
        re_enabled = False
        for p, txt in contents.items():
            if active_re.search(txt):
                print(f"[OK] {p.relative_to(ROOT)}: {label} ({cls}) ist aktiv registriert")
                found_active = True
                break
        if not found_active:
            for p, txt in list(contents.items()):
                if commented_re.search(txt):
                    contents[p] = commented_re.sub(r"\1\2", txt)
                    print(f"[OK] {p.relative_to(ROOT)}: Auskommentiertes {label} ({cls}) reaktiviert")
                    re_enabled = True
                    break
        if not found_active and not re_enabled:
            print(f"[FEHLER] {label} ({cls}) weder in src/gp2040.cpp noch in src/gp2040aux.cpp gefunden!")
            sys.exit(1)

    # 2. KeyboardHostAddon hart ausschliessen (verhindert PIO-USB-Port-Konflikt)
    if DISABLE_KEYBOARD_HOST_CPP:
        kb_active_re = re.compile(
            rf"^([ \t]*)(addons\.Load(?:USB)?Addon\s*\(\s*new\s+{re.escape(kb_cls)}\s*\([^)]*\)[^\n;]*;)",
            re.MULTILINE,
        )
        disabled_any = False
        for p, txt in list(contents.items()):
            if kb_active_re.search(txt):
                contents[p] = kb_active_re.sub(
                    r"\1// [PATCH 07: ersetzt durch GamepadUSBHost] \2",
                    txt,
                )
                print(f"[OK] {p.relative_to(ROOT)}: {kb_cls} deaktiviert")
                disabled_any = True
        if not disabled_any:
            print(f"[OK] Core 0/1: {kb_cls} bereits deaktiviert oder durch Patch 05 entfernt")

    for p, txt in contents.items():
        write_text(p, txt)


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
        found = False
        for line in cmake.splitlines():
            code_part = line.split("#", 1)[0]
            if src_file in code_part:
                found = True
                break
        if not found:
            print(f"[FEHLER] {src_file} fehlt oder ist auskommentiert in CMakeLists.txt!")
            sys.exit(1)
    print("[OK] CMakeLists.txt: Alle DDI- und Gamepad-USB-Host-Quelldateien sind aktiv")

    # 2. proto/config.proto pruefen
    proto_path = ROOT / "proto" / "config.proto"
    if proto_path.exists():
        proto = read_text(proto_path)
        for token in ("DualDirectionalOptions", "GamepadUSBHostOptions"):
            if not has_active_token(proto, rf"\b{token}\b"):
                print(f"[FEHLER] {token} fehlt oder ist auskommentiert in proto/config.proto!")
                sys.exit(1)
        print("[OK] proto/config.proto: DDI- und Gamepad-USB-Host-Nachrichten intakt")

    # 3. src/webconfig.cpp pruefen
    web_path = ROOT / "src" / "webconfig.cpp"
    if web_path.exists():
        web = read_text(web_path)
        for token in ("dualDirectionalOptions", "gamepadUSBHostOptions"):
            if not has_active_token(web, rf"\b{token}\b"):
                print(f"[FEHLER] {token} fehlt oder ist auskommentiert in src/webconfig.cpp!")
                sys.exit(1)
        print("[OK] src/webconfig.cpp: DDI- und Gamepad-USB-Host-API-Handler intakt")


def main() -> None:
    print(f"=== Patch 07 (v2): DDI + Gamepad USB Host (Board: {BOARD_CONFIG or '-'}) ===")
    ddi_macro, ddi_cls = detect_header_symbols(
        "headers/addons/dualdirectional.h", "DUAL_DIRECTIONAL_ENABLED", "DualDirectionalInput", required=True
    )
    gusb_macro, gusb_cls = detect_header_symbols(
        "headers/addons/gamepad_usb_host.h", "GAMEPAD_USB_HOST_ENABLED", "GamepadUSBHostAddon", required=True
    )
    kb_macro, kb_cls = detect_header_symbols(
        "headers/addons/keyboard_host.h", "KEYBOARD_HOST_ENABLED", "KeyboardHostAddon", required=False
    )

    # Header-Defaults setzen
    patch_header_default("headers/addons/dualdirectional.h", ddi_macro, "1")
    patch_header_default("headers/addons/gamepad_usb_host.h", gusb_macro, "1")
    patch_header_default("headers/addons/keyboard_host.h", kb_macro, "0")

    # BoardConfig, Config-Utils und Add-on-Registrierung (Core 0 + Core 1) patchen
    patch_board_config(ddi_macro, gusb_macro, kb_macro)
    patch_config_utils(ddi_macro, gusb_macro, kb_macro)
    patch_addon_registration(ddi_cls, gusb_cls, kb_cls)

    # Safety-Gate gegen Pruning-Fehler
    verify_build_and_webconfig()
    print("=== Patch 07 (v2) erfolgreich abgeschlossen ===")


if __name__ == "__main__":
    main()
