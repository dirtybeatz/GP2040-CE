#!/usr/bin/env python3
"""
Patch 06: Live P1/P2 Quick-Side-Swap (Macro Direction Mirroring)
- Standard: GPIO 8 im Modus SLIDER_PIN (HIGH=P1, LOW=P2, 20 ms Debounce)
- RAM-only State (0 Byte EEPROM)
- Spiegelt ausschliesslich LEFT <-> RIGHT fuer:
    1) Web-UI-Makros (InputMacro::runCurrentMacro)
    2) Hardcoded Macro Banks aus Patch 03 (headers/addons/hardcoded_macros.h)
- Automatischer BoardConfig.h-Konfliktschutz fuer $TARGET_BOARD
- OLED-Overlay kompatibel mit Patch 04 (Badge Zeile 7 rechts + 2s-Banner Zeile 0)
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import sys

ROOT = Path(".")
HDR_SIDE_SWAP = ROOT / "headers/addons/side_swap.h"
SRC_GP2040 = ROOT / "src/gp2040.cpp"
HDR_MACRO = ROOT / "headers/addons/input_macro.h"
SRC_MACRO = ROOT / "src/addons/input_macro.cpp"
HDR_HARDCODED = ROOT / "headers/addons/hardcoded_macros.h"
SRC_OLED = ROOT / "src/display/ui/screens/ButtonLayoutScreen.cpp"
HDR_GPGFX = ROOT / "headers/display/GPGFX.h"
CONFIGS_DIR = ROOT / "configs"

TRIGGER_MODES = {
    "SELECT_DOWN": 0,
    "SELECT_UP": 1,
    "SELECT_L3": 2,
    "SELECT_R3": 3,
    "GPIO_PIN": 4,
    "SLIDER_PIN": 5,
    "SLIDER_PIN_INV": 6,
}

OLED_MODES = {
    "bottom-right": 1,
    "top-right": 2,
    "banner-only": 3,
    "off": 0,
}

CRITICAL_HW_PIN_RE = re.compile(
    r"^(I2C\d?_PIN_(SDA|SCL)|BOARD_LEDS_PIN|USB_PERIPHERAL_PIN_DPLUS|SPI\d?_PIN_[A-Z0-9_]+|UART\d?_PIN_[A-Z0-9_]+)$"
)
DEFINE_LINE_RE = re.compile(
    r"^(\s*#define\s+)([A-Za-z0-9_]+)(\s+)(.+?)(\s*(?://.*|/\*.*\*/))?$"
)


def find_function_body_bounds(text: str, signature_pattern: str) -> tuple[int, int]:
    """Findet Start- ('{') und End-Index ('}') eines C++-Funktionskoerpers."""
    match = re.search(signature_pattern, text)
    if not match:
        raise RuntimeError(f"Funktionssignatur nicht gefunden: {signature_pattern}")

    open_brace = match.end() - 1
    depth = 0
    in_string = False
    in_char = False
    in_line_comment = False
    in_block_comment = False
    escape = False

    i = open_brace
    n = len(text)
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
        elif in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 1
        elif in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
        elif in_char:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == "'":
                in_char = False
        else:
            if ch == "/" and nxt == "/":
                in_line_comment = True
                i += 1
            elif ch == "/" and nxt == "*":
                in_block_comment = True
                i += 1
            elif ch == '"':
                in_string = True
            elif ch == "'":
                in_char = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return open_brace, i
        i += 1

    raise RuntimeError(f"Schliessende Klammer nicht gefunden fuer: {signature_pattern}")


def guard_board_configs(boards_raw: str, gpio_pin: int, allow_hw_conflict: bool) -> None:
    """Prueft und bereinigt Doppelbelegungen fuer gpio_pin in configs/<Board>/BoardConfig.h."""
    boards = [b.strip() for b in boards_raw.split(",") if b.strip()]
    if not boards:
        print("[WARN] Kein Ziel-Board gesetzt (--board / TARGET_BOARD); BoardConfig-Guard uebersprungen.")
        return

    pin_macro_names = {f"GPIO_PIN_{gpio_pin:02d}", f"GPIO_PIN_{gpio_pin}"}

    for board in boards:
        cfg_path = CONFIGS_DIR / board / "BoardConfig.h"
        if not cfg_path.is_file():
            sys.exit(f"[ERR] BoardConfig.h nicht gefunden fuer Board '{board}': {cfg_path}")

        lines = cfg_path.read_text(encoding="utf-8").splitlines()
        new_lines: list[str] = []
        hw_conflicts: list[str] = []
        fixes: list[str] = []

        for line in lines:
            m = DEFINE_LINE_RE.match(line)
            if not m:
                new_lines.append(line)
                continue

            prefix, macro, ws, val_raw, _comment = m.groups()
            val = val_raw.strip()

            # 1) GPIO_PIN_08 -> GpioAction::NONE
            if macro in pin_macro_names:
                if val != "GpioAction::NONE":
                    new_lines.append(
                        f"{prefix}{macro}{ws}GpioAction::NONE // [PATCH_06] reserviert fuer Side-Swap (vorher: {val})"
                    )
                    fixes.append(f"{macro}: {val} -> GpioAction::NONE")
                else:
                    new_lines.append(line)
                continue

            # Nur exakte ganzzahlige Werte pruefen (schont z. B. LEDS_BUTTON_B1 ueber PIN-Filter)
            int_match = re.fullmatch(r"\(?\s*(-?\d+)\s*\)?", val)
            if not int_match or int(int_match.group(1)) != gpio_pin:
                new_lines.append(line)
                continue

            if macro == "SIDE_SWAP_GPIO_PIN":
                new_lines.append(line)
                continue

            # 2) Kritische Hardware-Peripherie (OLED I2C, RGB LEDs, USB, SPI, UART)
            if CRITICAL_HW_PIN_RE.match(macro):
                hw_conflicts.append(f"{macro} = {gpio_pin}")
                new_lines.append(line)
                continue

            # 3) Sonstige Add-on-/Slider-PIN-Defines entschaerfen
            if "PIN" in macro:
                new_lines.append(
                    f"{prefix}{macro}{ws}-1 // [PATCH_06] Doppelbelegung mit GPIO {gpio_pin} entfernt"
                )
                fixes.append(f"{macro}: {gpio_pin} -> -1")
                continue

            new_lines.append(line)

        if hw_conflicts and not allow_hw_conflict:
            conflict_list = ", ".join(hw_conflicts)
            sys.exit(
                f"[ERR] HARDWARE-KONFLIKT in {cfg_path}: GPIO {gpio_pin} wird von kritischer "
                f"Peripherie genutzt ({conflict_list}). Waehle einen anderen Pin oder nutze --allow-hw-conflict."
            )

        if fixes:
            cfg_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
            print(f"[GUARD] {cfg_path} bereinigt fuer GPIO {gpio_pin}:")
            for fix in fixes:
                print(f"        - {fix}")
        else:
            print(f"[GUARD] {cfg_path}: GPIO {gpio_pin} ist bereits konfliktfrei.")


def write_side_swap_header(trigger_mode: int, gpio_pin: int, banner_ms: int) -> None:
    """Erzeugt den zentralen, EEPROM-freien Header headers/addons/side_swap.h."""
    header_code = f"""#ifndef _SIDE_SWAP_H_
#define _SIDE_SWAP_H_

#include <cstdint>
#include "gamepad.h"
#include "pico/stdlib.h"
#include "pico/time.h"
#include "hardware/gpio.h"

namespace SideSwap {{

constexpr int      TRIGGER_MODE = {trigger_mode};
constexpr int      GPIO_PIN     = {gpio_pin};
constexpr uint32_t BANNER_MS    = {banner_ms}U;
constexpr uint32_t COOLDOWN_MS  = 250U;
constexpr uint32_t DEBOUNCE_MS  = 20U;

struct RuntimeState {{
    volatile bool     sideP2Active;
    volatile bool     bannerActive;
    volatile uint32_t bannerUntilMs;
    bool              initialized;
    bool              sliderRawState;
    uint32_t          sliderLastChangeMs;
    bool              prevSwapTrigger;
    uint32_t          lastSwapToggleMs;
    bool              swapConsumedSelect;
}};

template <typename T = void>
struct StateHolder {{
    static RuntimeState instance;
}};

template <typename T>
RuntimeState StateHolder<T>::instance{{}};

inline RuntimeState& state() {{
    return StateHolder<>::instance;
}}

inline bool isSideP2() {{
    return state().sideP2Active;
}}

inline bool wasSelectConsumed() {{
    return state().swapConsumedSelect;
}}

inline const char* getOledShortTag() {{
    return state().sideP2Active ? "<P2" : "P1>";
}}

inline const char* getOledBanner() {{
    const RuntimeState& s = state();
    if (!s.bannerActive) {{
        return nullptr;
    }}
    return s.sideP2Active ? "   << SIDE: P2 >>    " : "   >> SIDE: P1 <<    ";
}}

inline void setSideP2(bool p2, uint32_t nowMs) {{
    RuntimeState& s = state();
    s.sideP2Active = p2;
    s.bannerUntilMs = nowMs + BANNER_MS;
    s.bannerActive = true;
}}

inline uint32_t mirrorButtonMask(uint32_t mask, bool mirror) {{
    if (!mirror) {{
        return mask;
    }}
    const bool hasLeft  = (mask & GAMEPAD_MASK_DL) != 0U;
    const bool hasRight = (mask & GAMEPAD_MASK_DR) != 0U;
    mask &= ~(GAMEPAD_MASK_DL | GAMEPAD_MASK_DR);
    if (hasLeft)  mask |= GAMEPAD_MASK_DR;
    if (hasRight) mask |= GAMEPAD_MASK_DL;
    return mask;
}}

inline uint8_t mirrorDpad(uint8_t dpad, bool mirror) {{
    if (!mirror) {{
        return dpad;
    }}
    const bool hasLeft  = (dpad & GAMEPAD_MASK_LEFT) != 0U;
    const bool hasRight = (dpad & GAMEPAD_MASK_RIGHT) != 0U;
    dpad &= static_cast<uint8_t>(~(GAMEPAD_MASK_LEFT | GAMEPAD_MASK_RIGHT));
    if (hasLeft)  dpad |= GAMEPAD_MASK_RIGHT;
    if (hasRight) dpad |= GAMEPAD_MASK_LEFT;
    return dpad;
}}

inline void initHardwareOnce(uint32_t nowMs) {{
    RuntimeState& s = state();
    if (s.initialized) {{
        return;
    }}
    s.initialized = true;

    if constexpr (TRIGGER_MODE >= 4 && GPIO_PIN >= 0 && GPIO_PIN <= 29) {{
        gpio_init(static_cast<uint>(GPIO_PIN));
        gpio_set_dir(static_cast<uint>(GPIO_PIN), GPIO_IN);
        gpio_pull_up(static_cast<uint>(GPIO_PIN));
        if constexpr (TRIGGER_MODE == 5 || TRIGGER_MODE == 6) {{
            busy_wait_us_32(50);
            const bool pinLow = (gpio_get(static_cast<uint>(GPIO_PIN)) == 0);
            const bool initialP2 = (TRIGGER_MODE == 5) ? pinLow : !pinLow;
            s.sideP2Active = initialP2;
            s.sliderRawState = initialP2;
            s.sliderLastChangeMs = nowMs;
            s.bannerActive = false;
        }}
    }}
}}

inline void update(Gamepad* gamepad) {{
    const uint32_t nowMs = static_cast<uint32_t>(time_us_64() / 1000ULL);
    initHardwareOnce(nowMs);

    RuntimeState& s = state();
    if (s.bannerActive && static_cast<int32_t>(s.bannerUntilMs - nowMs) <= 0) {{
        s.bannerActive = false;
    }}

    if constexpr (TRIGGER_MODE == 5 || TRIGGER_MODE == 6) {{
        if constexpr (GPIO_PIN >= 0 && GPIO_PIN <= 29) {{
            const bool pinLow = (gpio_get(static_cast<uint>(GPIO_PIN)) == 0);
            const bool targetP2 = (TRIGGER_MODE == 5) ? pinLow : !pinLow;
            if (targetP2 != s.sliderRawState) {{
                s.sliderRawState = targetP2;
                s.sliderLastChangeMs = nowMs;
            }} else if ((nowMs - s.sliderLastChangeMs >= DEBOUNCE_MS) && (targetP2 != s.sideP2Active)) {{
                setSideP2(targetP2, nowMs);
            }}
        }}
    }} else if constexpr (TRIGGER_MODE == 4) {{
        if constexpr (GPIO_PIN >= 0 && GPIO_PIN <= 29) {{
            const bool trigger = (gpio_get(static_cast<uint>(GPIO_PIN)) == 0);
            if (trigger && !s.prevSwapTrigger && (nowMs - s.lastSwapToggleMs >= COOLDOWN_MS)) {{
                setSideP2(!s.sideP2Active, nowMs);
                s.lastSwapToggleMs = nowMs;
            }}
            s.prevSwapTrigger = trigger;
        }}
    }} else {{
        if (gamepad == nullptr) {{
            return;
        }}
        const bool selectHeld = (gamepad->state.buttons & GAMEPAD_MASK_S1) != 0U;
        bool trigger = false;

        if constexpr (TRIGGER_MODE == 0) {{
            trigger = selectHeld && ((gamepad->state.dpad & GAMEPAD_MASK_DOWN) != 0U);
            if (trigger) gamepad->state.dpad &= static_cast<uint8_t>(~GAMEPAD_MASK_DOWN);
        }} else if constexpr (TRIGGER_MODE == 1) {{
            trigger = selectHeld && ((gamepad->state.dpad & GAMEPAD_MASK_UP) != 0U);
            if (trigger) gamepad->state.dpad &= static_cast<uint8_t>(~GAMEPAD_MASK_UP);
        }} else if constexpr (TRIGGER_MODE == 2) {{
            trigger = selectHeld && ((gamepad->state.buttons & GAMEPAD_MASK_L3) != 0U);
            if (trigger) gamepad->state.buttons &= ~GAMEPAD_MASK_L3;
        }} else if constexpr (TRIGGER_MODE == 3) {{
            trigger = selectHeld && ((gamepad->state.buttons & GAMEPAD_MASK_R3) != 0U);
            if (trigger) gamepad->state.buttons &= ~GAMEPAD_MASK_R3;
        }}

        if (!selectHeld) {{
            s.swapConsumedSelect = false;
        }}
        if (trigger && !s.prevSwapTrigger && (nowMs - s.lastSwapToggleMs >= COOLDOWN_MS)) {{
            setSideP2(!s.sideP2Active, nowMs);
            s.lastSwapToggleMs = nowMs;
            if (selectHeld) {{
                s.swapConsumedSelect = true;
            }}
        }}
        s.prevSwapTrigger = trigger;
    }}
}}

}} // namespace SideSwap

#endif // _SIDE_SWAP_H_
"""
    HDR_SIDE_SWAP.parent.mkdir(parents=True, exist_ok=True)
    HDR_SIDE_SWAP.write_text(header_code, encoding="utf-8", newline="\n")
    print(f"[OK] Geschrieben: {HDR_SIDE_SWAP}")


def patch_gp2040_cpp() -> None:
    """Bindet SideSwap::update(gamepad) vor addons.PreprocessAddons() ein."""
    text = SRC_GP2040.read_text(encoding="utf-8")
    include_line = '#include "addons/side_swap.h"'

    if include_line not in text:
        m_inc = re.search(r'(#include\s+"gp2040\.h"\s*\n)', text)
        if m_inc:
            text = text[: m_inc.end()] + include_line + "\n" + text[m_inc.end() :]
        else:
            text = include_line + "\n" + text

    if "SideSwap::update(" not in text:
        m_pre = re.search(r"^([ \t]*)addons\.PreprocessAddons\(\);", text, flags=re.MULTILINE)
        if not m_pre:
            sys.exit("[ERR] addons.PreprocessAddons() nicht gefunden in src/gp2040.cpp")
        indent = m_pre.group(1)
        inject = f"{indent}SideSwap::update(gamepad);\n"
        text = text[: m_pre.start()] + inject + text[m_pre.start() :]
        SRC_GP2040.write_text(text, encoding="utf-8", newline="\n")
        print("[OK] src/gp2040.cpp gepatcht (SideSwap::update vor PreprocessAddons).")
    else:
        print("[SKIP] src/gp2040.cpp bereits gepatcht.")


def patch_input_macro() -> None:
    """Bindet Mid-Combo-Lock & Richtungsspiegelung in InputMacro (Web-UI-Makros) ein."""
    hdr = HDR_MACRO.read_text(encoding="utf-8")
    if "activeMacroMirrored" not in hdr:
        updated_hdr, count = re.subn(
            r"(\bbool\s+isMacroRunning\s*;)",
            r"\1\n    bool activeMacroMirrored = false;",
            hdr,
            count=1,
        )
        if count != 1:
            sys.exit("[ERR] bool isMacroRunning; nicht gefunden in headers/addons/input_macro.h")
        HDR_MACRO.write_text(updated_hdr, encoding="utf-8", newline="\n")
        print("[OK] headers/addons/input_macro.h gepatcht.")
    else:
        print("[SKIP] headers/addons/input_macro.h bereits gepatcht.")

    src = SRC_MACRO.read_text(encoding="utf-8")
    if "SideSwap::mirrorButtonMask" in src:
        print("[SKIP] src/addons/input_macro.cpp bereits gepatcht.")
        return

    include_line = '#include "addons/side_swap.h"'
    if include_line not in src:
        m_inc = re.search(r'(#include\s+"addons/input_macro\.h"\s*\n)', src)
        if m_inc:
            src = src[: m_inc.end()] + include_line + "\n" + src[m_inc.end() :]
        else:
            src = include_line + "\n" + src

    # 1) Mid-Combo-Lock beim Start eines Makros in checkMacroAction()
    src, c1 = re.subn(
        r"(\bisMacroRunning\s*=\s*true\s*;)",
        r"\1\n        activeMacroMirrored = SideSwap::isSideP2();",
        src,
        count=1,
    )
    if c1 != 1:
        sys.exit("[ERR] isMacroRunning = true; nicht gefunden in src/addons/input_macro.cpp")

    # 2) Spiegelung in runCurrentMacro() direkt bei buttonMask = macroInput.buttonMask;
    src, c2 = re.subn(
        r"uint32_t\s+buttonMask\s*=\s*macroInput\.buttonMask\s*;",
        "uint32_t buttonMask = SideSwap::mirrorButtonMask(macroInput.buttonMask, activeMacroMirrored);",
        src,
        count=1,
    )
    if c2 != 1:
        sys.exit("[ERR] uint32_t buttonMask = macroInput.buttonMask; nicht gefunden in src/addons/input_macro.cpp")

    SRC_MACRO.write_text(src, encoding="utf-8", newline="\n")
    print("[OK] src/addons/input_macro.cpp gepatcht (Web-UI-Makros + Mid-Combo-Lock).")


def patch_hardcoded_banks() -> None:
    """Bindet Mid-Combo-Lock & Richtungsspiegelung in Patch 03 (Hardcoded Banks) ein, falls aktiv."""
    if not HDR_HARDCODED.is_file():
        print("[INFO] headers/addons/hardcoded_macros.h nicht vorhanden (Patch 03 inaktiv).")
        return

    text = HDR_HARDCODED.read_text(encoding="utf-8")
    if "SideSwap::mirrorDpad" in text:
        print("[SKIP] headers/addons/hardcoded_macros.h bereits gepatcht.")
        return

    include_line = '#include "addons/side_swap.h"'
    if include_line not in text:
        m_inc = re.search(r'(#include\s+"gamepad\.h"\s*\n)', text)
        if m_inc:
            text = text[: m_inc.end()] + include_line + "\n" + text[m_inc.end() :]
        else:
            text = include_line + "\n" + text

    # 1) activeMirrored in RuntimeState aufnehmen (mit oder ohne = false)
    text, c_state = re.subn(
        r"(\bbool\s+isPlaying(?:\s*=\s*false)?\s*;)",
        r"\1\n    bool activeMirrored;",
        text,
        count=1,
    )
    if c_state != 1:
        sys.exit("[ERR] RuntimeState::isPlaying nicht gefunden in headers/addons/hardcoded_macros.h")

    # 2) Mid-Combo-Lock in startSequence()
    text, c_start = re.subn(
        r"(\bs\.isPlaying\s*=\s*true\s*;)",
        r"\1\n    s.activeMirrored = SideSwap::isSideP2();",
        text,
        count=1,
    )
    if c_start != 1:
        sys.exit("[ERR] s.isPlaying = true; nicht gefunden in headers/addons/hardcoded_macros.h")

    # 3) Select-Konfliktschutz fuer Hotkey-Modi
    text = re.sub(
        r"(if\s*\(\s*selectReleased\s*&&\s*!s\.selectConsumed\s*\))",
        r"if (SideSwap::wasSelectConsumed()) { s.selectConsumed = true; }\n    \1",
        text,
        count=1,
    )

    # 4) D-Pad-Ausgabe der Hardcoded-Steps spiegeln
    text, c_dpad = re.subn(
        r"gamepad->state\.dpad\s*=\s*static_cast<uint8_t>\(\(step\.buttonMask\s*>>\s*16\)\s*&\s*0x0FU\)\s*;",
        "gamepad->state.dpad    = SideSwap::mirrorDpad(static_cast<uint8_t>((step.buttonMask >> 16) & 0x0FU), s.activeMirrored);",
        text,
        count=1,
    )
    if c_dpad != 1:
        sys.exit("[ERR] HardcodedMacros dpad-Zuweisung nicht gefunden in headers/addons/hardcoded_macros.h")

    HDR_HARDCODED.write_text(text, encoding="utf-8", newline="\n")
    print("[OK] headers/addons/hardcoded_macros.h gepatcht (Hardcoded Banks + Mid-Combo-Lock).")


def patch_oled_cpp(oled_mode: int) -> None:
    """Zeigt P1>/P2-Badge und 2-Sekunden-Invert-Banner auf dem OLED an (kompatibel mit Patch 04)."""
    if oled_mode == 0:
        print("[SKIP] OLED-Anzeige fuer Patch 06 deaktiviert (--oled-mode off).")
        return

    text = SRC_OLED.read_text(encoding="utf-8")
    if "SideSwap::getOledBanner" in text:
        print("[SKIP] src/display/ui/screens/ButtonLayoutScreen.cpp bereits gepatcht.")
        return

    has_invert = True
    if HDR_GPGFX.is_file():
        gfx_h = HDR_GPGFX.read_text(encoding="utf-8")
        m_dt = re.search(r"drawText\s*\(([^)]*)\)", gfx_h)
        if m_dt and m_dt.group(1).count(",") < 3:
            has_invert = False

    include_line = '#include "addons/side_swap.h"'
    if include_line not in text:
        m_inc = re.search(r'(#include\s+"ButtonLayoutScreen\.h"\s*\n)', text)
        if m_inc:
            text = text[: m_inc.end()] + include_line + "\n" + text[m_inc.end() :]
        else:
            text = include_line + "\n" + text

    _, draw_close = find_function_body_bounds(text, r"void\s+ButtonLayoutScreen::drawScreen\s*\([^)]*\)\s*\{")

    badge_inv = ", SideSwap::isSideP2() ? 1 : 0" if has_invert else ""
    banner_inv = ", 1" if has_invert else ""

    badge_line = ""
    if oled_mode == 1:  # bottom-right (Zeile 7, Spalte 18 — kollidiert nicht mit Patch 04 in Zeile 6)
        badge_line = f"    getRenderer()->drawText(18, 7, std::string(SideSwap::getOledShortTag()){badge_inv});\n"
    elif oled_mode == 2:  # top-right (Zeile 0, Spalte 18)
        badge_line = f"    getRenderer()->drawText(18, 0, std::string(SideSwap::getOledShortTag()){badge_inv});\n"

    oled_inject = (
        "\n"
        "    // Patch 06: Live P1/P2 Quick-Side-Swap OLED-Anzeige\n"
        f"{badge_line}"
        "    if (const char* swBanner = SideSwap::getOledBanner()) {\n"
        f"        getRenderer()->drawText(0, 0, std::string(swBanner){banner_inv});\n"
        "    }\n"
    )

    updated = text[:draw_close] + oled_inject + text[draw_close:]
    SRC_OLED.write_text(updated, encoding="utf-8", newline="\n")
    print("[OK] src/display/ui/screens/ButtonLayoutScreen.cpp gepatcht.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Patch 06: Live P1/P2 Quick-Side-Swap")
    parser.add_argument("--trigger", choices=TRIGGER_MODES.keys(), default="SLIDER_PIN")
    parser.add_argument("--gpio-pin", type=int, default=8)
    parser.add_argument("--oled-mode", choices=OLED_MODES.keys(), default="bottom-right")
    parser.add_argument("--banner-ms", type=int, default=2000)
    parser.add_argument("--board", default="", help="Board-Ordner aus configs/ (Fallback: $TARGET_BOARD)")
    parser.add_argument("--guard-boardconfig", action="store_true")
    parser.add_argument("--allow-hw-conflict", action="store_true")
    args = parser.parse_args()

    needs_pin = args.trigger in ("GPIO_PIN", "SLIDER_PIN", "SLIDER_PIN_INV")
    if needs_pin and not (0 <= args.gpio_pin <= 29):
        sys.exit(f"[ERR] Bei --trigger {args.trigger} muss --gpio-pin zwischen 0 und 29 liegen.")

    board_target = args.board.strip() or os.environ.get("TARGET_BOARD", "").strip()
    if needs_pin and args.guard_boardconfig:
        guard_board_configs(board_target, args.gpio_pin, args.allow_hw_conflict)

    write_side_swap_header(TRIGGER_MODES[args.trigger], args.gpio_pin, args.banner_ms)
    patch_gp2040_cpp()
    patch_input_macro()
    patch_hardcoded_banks()
    patch_oled_cpp(OLED_MODES[args.oled_mode])
    print(
        f"[FERTIG] Patch 06 aktiv (board={board_target or '-'}, trigger={args.trigger}, "
        f"gpio={args.gpio_pin}, oled={args.oled_mode}, guard={args.guard_boardconfig})."
    )


if __name__ == "__main__":
    main()
