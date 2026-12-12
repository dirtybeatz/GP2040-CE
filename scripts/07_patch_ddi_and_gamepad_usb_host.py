#!/usr/bin/env python3
"""
Patch 07: Dual Directional Input (DDI) voll aktivieren +
          Gamepad USB Host statt Keyboard Host erzwingen.

Steuerbar ueber Umgebungsvariablen:
  BOARD_CONFIG              z.B. FlatboxRev4 oder Haute42COSMOX (optional)
  DDI_DPAD_MODE             DPAD_MODE_DIGITAL | DPAD_MODE_LEFT_ANALOG | DPAD_MODE_RIGHT_ANALOG
  DDI_COMBINE_MODE          DUAL_DIRECTIONAL_COMBINE_MIXED (oder 0/1/2/3)
  DDI_FOUR_WAY_MODE         0 oder 1
  ENABLE_USB_PERIPHERAL     1 (Standard) -> aktiviert USB Host Peripherie-Default
  USB_HOST_DP_PIN           Optional: ueberschreibt PIN_USB_HOST_DP nur wenn gesetzt (z.B. 28)
  USB_HOST_5V_PIN           Optional: ueberschreibt PIN_USB_HOST_5V nur wenn gesetzt (z.B. -1)
  DISABLE_KEYBOARD_HOST_CPP 1 (Standard) -> kommentiert KeyboardHostAddon in src/gp2040.cpp aus
"""

import os
import re
import sys
from pathlib import Path

ROOT = Path(".").resolve()

BOARD_CONFIG = os.environ.get("BOARD_CONFIG", "").strip()
DDI_DPAD_MODE = os.environ.get("DDI_DPAD_MODE", "DPAD_MODE_DIGITAL").strip()
DDI_COMBINE_MODE = os.environ.get("DDI_COMBINE_MODE", "").strip()
DDI_FOUR_WAY_MODE = os.environ.get("DDI_FOUR_WAY_MODE", "0").strip()
ENABLE_USB_PERIPHERAL = os.environ.get("ENABLE_USB_PERIPHERAL", "1").strip() == "1"
USB_HOST_DP_PIN = os.environ.get("USB_HOST_DP_PIN", "").strip()
USB_HOST_5V_PIN = os.environ.get("USB_HOST_5V_PIN", "").strip()
DISABLE_KEYBOARD_HOST_CPP = os.environ.get("DISABLE_KEYBOARD_HOST_CPP", "1").strip() == "1"


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8", newline="\n")


def detect_header_symbols(header_rel: str, fallback_macro: str, fallback_class: str):
    """Erkennt das exakte *_ENABLED Makro und den Klassennamen direkt aus dem Header."""
    p = ROOT / header_rel
    if not p.exists():
        print(f"[FEHLER] Header fehlt: {header_rel}")
        sys.exit(1)
    text = read_text(p)

    macro_match = re.search(r"#ifndef\s+([A-Z0-9_]+ENABLED)\b", text)
    if not macro_match:
        macro_match = re.search(r"#define\s+([A-Z0-9_]+ENABLED)\b", text)
    macro = macro_match.group(1) if macro_match else fallback_macro

    class_match = re.search(r"class\s+([A-Za-z0-9_]+)\s*:\s*public\s+GPAddon", text)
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
    """Aktualisiert ein vorhandenes #define oder bereitet es fuer den Patch-Block vor."""
    pattern = re.compile(rf"^(\s*#define\s+{re.escape(macro)}\s+)([^\r\n/]+)", re.MULTILINE)
    if pattern.search(text):
        return pattern.sub(rf"\g<1>{value}", text)
    return text


def patch_board_config(ddi_macro: str, gusb_macro: str, kb_macro: str) -> None:
    if not BOARD_CONFIG:
        print("[INFO] BOARD_CONFIG nicht gesetzt -> nur Header-Defaults & Core-Dateien gepatcht")
        return

    bc_path = ROOT / "configs" / BOARD_CONFIG / "BoardConfig.h"
    if not bc_path.exists():
        print(f"[FEHLER] BoardConfig.h nicht gefunden: {bc_path}")
        sys.exit(1)

    text = read_text(bc_path)

    # Vorhandenen Patch-07-Block entfernen (fuer saubere Idempotenz)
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


def patch_config_utils(ddi_macro: str, gusb_macro: str, kb_macro: str) -> None:
    p = ROOT / "src" / "config_utils.cpp"
    if not p.exists():
        print("[FEHLER] src/config_utils.cpp nicht gefunden!")
        sys.exit(1)

    text = read_text(p)

    # 1. DDI muss vorhanden und standardmaessig aktiv sein
    if "dualDirectionalOptions" not in text:
        print("[FEHLER] dualDirectionalOptions fehlt in src/config_utils.cpp (von 05_prune_addons.py entfernt?)")
        sys.exit(1)

    text = re.sub(
        r"(dualDirectionalOptions\.enabled\s*=\s*)([^;]+);",
        rf"\g<1>{ddi_macro};",
        text,
    )

    # 2. Gamepad USB Host muss vorhanden und standardmaessig aktiv sein
    gusb_field_match = re.search(r"([A-Za-z0-9_]*[Gg]amepad[Uu][Ss][Bb][Hh]ostOptions)\.enabled", text)
    if not gusb_field_match:
        print("[FEHLER] gamepadUSBHostOptions fehlt in src/config_utils.cpp (von 05_prune_addons.py entfernt?)")
        sys.exit(1)

    gusb_field = gusb_field_match.group(1)
    text = re.sub(
        rf"({re.escape(gusb_field)}\.enabled\s*=\s*)([^;]+);",
        rf"\g<1>{gusb_macro};",
        text,
    )

    # 3. Keyboard Host hart deaktivieren (falls noch nicht durch 05_prune_addons.py entfernt)
    if "keyboardHostOptions" in text:
        text = re.sub(
            r"(keyboardHostOptions\.enabled\s*=\s*)([^;]+);",
            r"\g<1>false;",
            text,
        )
        print("[OK] src/config_utils.cpp: keyboardHostOptions.enabled = false gesetzt")
    else:
        print("[OK] src/config_utils.cpp: keyboardHostOptions bereits vollstaendig gepruned")

    write_text(p, text)
    print(f"[OK] src/config_utils.cpp: DDI ({ddi_macro}) & {gusb_field} ({gusb_macro}) aktiviert")


def patch_gp2040_cpp(ddi_cls: str, gusb_cls: str, kb_cls: str) -> None:
    p = ROOT / "src" / "gp2040.cpp"
    if not p.exists():
        print("[FEHLER] src/gp2040.cpp nicht gefunden!")
        sys.exit(1)

    text = read_text(p)

    # Sicherstellen, dass DDI und GamepadUSBHost NICHT auskommentiert wurden
    for cls, label in [(ddi_cls, "DDI"), (gusb_cls, "Gamepad USB Host")]:
        active_pattern = re.compile(rf"^\s*addons\.LoadAddon\s*\(\s*new\s+{re.escape(cls)}\s*\(\s*\)\s*\)\s*;", re.MULTILINE)
        commented_pattern = re.compile(rf"^(\s*)//\s*(addons\.LoadAddon\s*\(\s*new\s+{re.escape(cls)}\s*\(\s*\)\s*\)\s*;)", re.MULTILINE)
        if active_pattern.search(text):
            print(f"[OK] src/gp2040.cpp: {label} ({cls}) ist aktiv registriert")
        elif commented_pattern.search(text):
            text = commented_pattern.sub(r"\1\2", text)
            print(f"[OK] src/gp2040.cpp: Auskommentiertes {label} ({cls}) reaktiviert")
        else:
            print(f"[FEHLER] {cls} nicht in src/gp2040.cpp gefunden!")
            sys.exit(1)

    # KeyboardHostAddon optional komplett vom Laden ausschliessen (verhindert USB-Host-Konflikt)
    if DISABLE_KEYBOARD_HOST_CPP:
        kb_pattern = re.compile(
            rf"^(\s*)(addons\.LoadAddon\s*\(\s*new\s+{re.escape(kb_cls)}\s*\(\s*\)\s*\)\s*;)",
            re.MULTILINE,
        )
        if kb_pattern.search(text):
            text = kb_pattern.sub(r"\1// [PATCH 07: ersetzt durch GamepadUSBHost] \2", text)
            print(f"[OK] src/gp2040.cpp: {kb_cls} deaktiviert")
        else:
            print(f"[OK] src/gp2040.cpp: {kb_cls} bereits deaktiviert oder entfernt")

    write_text(p, text)


def verify_build_and_webconfig() -> None:
    # 1. CMakeLists.txt pruefen
    cmake = read_text(ROOT / "CMakeLists.txt")
    required_sources = [
        "src/addons/dualdirectional.cpp",
        "src/addons/gamepad_usb_host.cpp",
        "src/addons/gamepad_usb_host_listener.cpp",
    ]
    for src_file in required_sources:
        if not re.search(rf"^\s*{re.escape(src_file)}\b", cmake, re.MULTILINE):
            print(f"[FEHLER] {src_file} fehlt oder ist auskommentiert in CMakeLists.txt!")
            sys.exit(1)
    print("[OK] CMakeLists.txt: Alle DDI- und Gamepad-USB-Host-Quelldateien sind aktiv")

    # 2. proto/config.proto pruefen
    proto_path = ROOT / "proto" / "config.proto"
    if proto_path.exists():
        proto = read_text(proto_path)
        if "DualDirectionalOptions" not in proto or "GamepadUSBHostOptions" not in proto:
            print("[FEHLER] DualDirectionalOptions oder GamepadUSBHostOptions fehlt in proto/config.proto!")
            sys.exit(1)
        print("[OK] proto/config.proto: DDI- und Gamepad-USB-Host-Felder intakt")

    # 3. src/webconfig.cpp pruefen
    web_path = ROOT / "src" / "webconfig.cpp"
    if web_path.exists():
        web = read_text(web_path)
        if "dualDirectionalOptions" not in web:
            print("[FEHLER] dualDirectionalOptions fehlt in src/webconfig.cpp!")
            sys.exit(1)
        if not re.search(r"[Gg]amepad[Uu][Ss][Bb][Hh]ostOptions", web):
            print("[FEHLER] gamepadUSBHostOptions fehlt in src/webconfig.cpp!")
            sys.exit(1)
        print("[OK] src/webconfig.cpp: DDI- und Gamepad-USB-Host-API-Handler intakt")


def main() -> None:
    print("=== Patch 07: DDI + Gamepad USB Host (statt Keyboard Host) ===")
    ddi_macro, ddi_cls = detect_header_symbols(
        "headers/addons/dualdirectional.h", "DUAL_DIRECTIONAL_ENABLED", "DualDirectionalInput"
    )
    gusb_macro, gusb_cls = detect_header_symbols(
        "headers/addons/gamepad_usb_host.h", "GAMEPAD_USB_HOST_ENABLED", "GamepadUSBHostAddon"
    )
    kb_macro, kb_cls = detect_header_symbols(
        "headers/addons/keyboard_host.h", "KEYBOARD_HOST_ENABLED", "KeyboardHostAddon"
    )

    # Header-Defaults setzen
    patch_header_default("headers/addons/dualdirectional.h", ddi_macro, "1")
    patch_header_default("headers/addons/gamepad_usb_host.h", gusb_macro, "1")
    patch_header_default("headers/addons/keyboard_host.h", kb_macro, "0")

    # BoardConfig, Config-Utils und Add-on-Registrierung patchen
    patch_board_config(ddi_macro, gusb_macro, kb_macro)
    patch_config_utils(ddi_macro, gusb_macro, kb_macro)
    patch_gp2040_cpp(ddi_cls, gusb_cls, kb_cls)

    # Safety-Gate gegen Pruning-Fehler
    verify_build_and_webconfig()
    print("=== Patch 07 erfolgreich abgeschlossen ===")


if __name__ == "__main__":
    main()
