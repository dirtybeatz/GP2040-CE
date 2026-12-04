#!/usr/bin/env python3
"""
Patch 06: Live P1/P2 Quick-Side-Swap (Macro Direction Mirroring)
- Standard-Pin: GPIO 8 im Modus SLIDER_PIN (HIGH=P1, LOW=P2, 20 ms Debounce)
- RAM-only State (0 Byte EEPROM)
- Automatischer BoardConfig.h-Konfliktschutz (Button-/Slider-Cleanup + Hardware-Schutz)
- Spiegelt ausschliesslich LEFT <-> RIGHT fuer Makro-Ausgaben (Web-UI + Hardcoded Banks)
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

ROOT = Path(".")
HDR_MACRO = ROOT / "headers/addons/input_macro.h"
SRC_MACRO = ROOT / "src/addons/input_macro.cpp"
SRC_OLED = ROOT / "src/display/ui/screens/ButtonLayoutScreen.cpp"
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
        else:
            if ch == "/" and nxt == "/":
                in_line_comment = True
                i += 1
            elif ch == "/" and nxt == "*":
                in_block_comment = True
                i += 1
            elif ch == '"':
                in_string = True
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
        print("[WARN] Kein --board angegeben; BoardConfig.h-Konfliktschutz uebersprungen.")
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

            prefix, macro, ws, val_raw, comment = m.groups()
            val = val_raw.strip()
            comment = comment or ""

            # 1) Standard GPIO_PIN_XX -> GpioAction::NONE
            if macro in pin_macro_names:
                if val != "GpioAction::NONE":
                    new_lines.append(
                        f"{prefix}{macro}{ws}GpioAction::NONE // [PATCH_06] reserviert fuer Side-Swap (vorher: {val})"
                    )
                    fixes.append(f"{macro}: {val} -> GpioAction::NONE")
                else:
                    new_lines.append(line)
                continue

            # Ganzzahligen Pin-Wert extrahieren (z. B. "8" oder "(8)")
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

            # 3) Sonstige Add-on-/Slider-/Button-Pin-Defines entschaerfen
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
            print(f"[GUARD] {cfg_path}: GPIO {gpio_pin} konfliktfrei.")


def patch_header(trigger_mode: int, gpio_pin: int, banner_ms: int) -> None:
    text = HDR_MACRO.read_text(encoding="utf-8")
    if "PATCH_06_SIDE_SWAP" in text:
        print("[SKIP] headers/addons/input_macro.h bereits gepatcht.")
        return

    defines = f"""// --- PATCH_06_SIDE_SWAP_CONFIG ---
#ifndef SIDE_SWAP_TRIGGER_MODE
#define SIDE_SWAP_TRIGGER_MODE {trigger_mode}
#endif
#ifndef SIDE_SWAP_GPIO_PIN
#define SIDE_SWAP_GPIO_PIN {gpio_pin}
#endif
#ifndef SIDE_SWAP_BANNER_MS
#define SIDE_SWAP_BANNER_MS {banner_ms}U
#endif
#ifndef SIDE_SWAP_COOLDOWN_MS
#define SIDE_SWAP_COOLDOWN_MS 250U
#endif
#ifndef SIDE_SWAP_DEBOUNCE_MS
#define SIDE_SWAP_DEBOUNCE_MS 20U
#endif
// --- END PATCH_06_SIDE_SWAP_CONFIG ---
"""

    class_inject = """
    // --- PATCH_06_SIDE_SWAP API ---
    static bool isSideP2() { return sideP2Active; }
    static void setSideP2(bool p2);
    static void toggleSideSwap();
    static uint32_t getSideSwapBannerUntil() { return sideSwapBannerUntilMs; }
    static bool wasSideSwapTriggeredWithSelect() { return swapConsumedSelect; }

    static inline uint32_t mirrorMacroMask(uint32_t mask, bool mirror) {
        if (!mirror) return mask;
        const bool hasLeft  = (mask & GAMEPAD_MASK_DL) != 0;
        const bool hasRight = (mask & GAMEPAD_MASK_DR) != 0;
        mask &= ~(GAMEPAD_MASK_DL | GAMEPAD_MASK_DR);
        if (hasLeft)  mask |= GAMEPAD_MASK_DR;
        if (hasRight) mask |= GAMEPAD_MASK_DL;
        return mask;
    }

    static inline uint8_t mirrorDpad(uint8_t dpad, bool mirror) {
        if (!mirror) return dpad;
        const bool hasLeft  = (dpad & GAMEPAD_MASK_LEFT) != 0;
        const bool hasRight = (dpad & GAMEPAD_MASK_RIGHT) != 0;
        dpad &= ~(GAMEPAD_MASK_LEFT | GAMEPAD_MASK_RIGHT);
        if (hasLeft)  dpad |= GAMEPAD_MASK_RIGHT;
        if (hasRight) dpad |= GAMEPAD_MASK_LEFT;
        return dpad;
    }

private:
    static bool sideP2Active;
    static uint32_t sideSwapBannerUntilMs;
    static bool swapConsumedSelect;
    bool prevSwapTrigger = false;
    uint32_t lastSwapToggleMs = 0;
    bool sliderRawState = false;
    uint32_t sliderLastChangeMs = 0;
    bool activeMacroMirrored = false;
public:
"""

    updated = re.sub(
        r"(class\s+InputMacro[^{]*\{)",
        lambda m: defines + "\n" + m.group(1) + "\npublic:" + class_inject,
        text,
        count=1,
    )
    if updated == text:
        sys.exit("[ERR] class InputMacro nicht gefunden in headers/addons/input_macro.h")

    HDR_MACRO.write_text(updated, encoding="utf-8")
    print("[OK] headers/addons/input_macro.h gepatcht.")


def patch_macro_cpp() -> None:
    text = SRC_MACRO.read_text(encoding="utf-8")
    if "PATCH_06_SIDE_SWAP" in text:
        print("[SKIP] src/addons/input_macro.cpp bereits gepatcht.")
        return

    extra_includes = []
    if '#include "helper.h"' not in text:
        extra_includes.append('#include "helper.h"')
    extra_includes.append(
        "#if SIDE_SWAP_TRIGGER_MODE >= 4\n"
        '#include "pico/stdlib.h"\n'
        '#include "hardware/gpio.h"\n'
        "#endif"
    )
    text = "\n".join(extra_includes) + "\n" + text

    statics_block = """
// --- PATCH_06_SIDE_SWAP STATICS ---
bool InputMacro::sideP2Active = false;
uint32_t InputMacro::sideSwapBannerUntilMs = 0;
bool InputMacro::swapConsumedSelect = false;

void InputMacro::setSideP2(bool p2) {
    sideP2Active = p2;
    sideSwapBannerUntilMs = getMillis() + SIDE_SWAP_BANNER_MS;
}

void InputMacro::toggleSideSwap() {
    setSideP2(!sideP2Active);
}

namespace {
struct SideSwapDpadGuard {
    Gamepad * gamepad;
    uint8_t preDpad;
    bool mirror;
    bool & handled;

    ~SideSwapDpadGuard() {
        // Fallback fuer Patch 03 (Hardcoded Macro Banks)
        if (!handled && mirror && gamepad != nullptr) {
            const uint8_t cur = gamepad->state.dpad;
            if (cur != preDpad) {
                const uint8_t added = cur & static_cast<uint8_t>(~preDpad);
                const uint8_t kept = cur & preDpad;
                const bool macroSetHoriz = (added & (GAMEPAD_MASK_LEFT | GAMEPAD_MASK_RIGHT)) != 0;
                const bool macroCleared = (preDpad & ~cur) != 0;
                if (macroCleared) {
                    gamepad->state.dpad = InputMacro::mirrorDpad(cur, true);
                } else if (macroSetHoriz) {
                    const uint8_t mirroredAdded = InputMacro::mirrorDpad(added, true);
                    gamepad->state.dpad = static_cast<uint8_t>(kept | mirroredAdded);
                }
            }
        }
    }
};
} // namespace
// --- END PATCH_06_SIDE_SWAP STATICS ---
"""

    setup_open, _ = find_function_body_bounds(text, r"void\s+InputMacro::setup\s*\(\s*\)\s*\{")
    setup_inject = """
    // --- PATCH_06_SIDE_SWAP GPIO / SLIDER SETUP ---
#if SIDE_SWAP_TRIGGER_MODE >= 4
    if (SIDE_SWAP_GPIO_PIN >= 0 && SIDE_SWAP_GPIO_PIN <= 29) {
        gpio_init(SIDE_SWAP_GPIO_PIN);
        gpio_set_dir(SIDE_SWAP_GPIO_PIN, GPIO_IN);
        gpio_pull_up(SIDE_SWAP_GPIO_PIN);
#if SIDE_SWAP_TRIGGER_MODE == 5 || SIDE_SWAP_TRIGGER_MODE == 6
        busy_wait_us_32(50);
        const bool pinLow = (gpio_get(SIDE_SWAP_GPIO_PIN) == 0);
        const bool initialP2 = (SIDE_SWAP_TRIGGER_MODE == 5) ? pinLow : !pinLow;
        sideP2Active = initialP2;
        activeMacroMirrored = initialP2;
        sliderRawState = initialP2;
        sliderLastChangeMs = getMillis();
        sideSwapBannerUntilMs = 0;
#endif
    }
#endif
"""
    text = text[: setup_open + 1] + setup_inject + text[setup_open + 1 :]

    proc_match = re.search(r"void\s+InputMacro::process\s*\(\s*\)\s*\{", text)
    if not proc_match:
        sys.exit("[ERR] void InputMacro::process() nicht gefunden.")
    text = text[: proc_match.start()] + statics_block + "\n" + text[proc_match.start() :]

    proc_open, proc_close = find_function_body_bounds(text, r"void\s+InputMacro::process\s*\(\s*\)\s*\{")
    proc_top_inject = """
    // --- PATCH_06_SIDE_SWAP PROCESS HOOK ---
    bool sideSwapHandled = false;
    Gamepad * sideSwapPad = Storage::getInstance().GetGamepad();
    {
        const uint32_t nowMs = getMillis();

#if SIDE_SWAP_TRIGGER_MODE == 5 || SIDE_SWAP_TRIGGER_MODE == 6
        if (SIDE_SWAP_GPIO_PIN >= 0 && SIDE_SWAP_GPIO_PIN <= 29) {
            const bool pinLow = (gpio_get(SIDE_SWAP_GPIO_PIN) == 0);
            const bool targetP2 = (SIDE_SWAP_TRIGGER_MODE == 5) ? pinLow : !pinLow;
            if (targetP2 != sliderRawState) {
                sliderRawState = targetP2;
                sliderLastChangeMs = nowMs;
            } else if ((nowMs - sliderLastChangeMs >= SIDE_SWAP_DEBOUNCE_MS) && (targetP2 != sideP2Active)) {
                setSideP2(targetP2);
            }
        }
#else
        bool swapTrigger = false;
        const bool selectHeld = (sideSwapPad->state.buttons & GAMEPAD_MASK_S1) != 0;

#if SIDE_SWAP_TRIGGER_MODE == 0
        swapTrigger = selectHeld && ((sideSwapPad->state.dpad & GAMEPAD_MASK_DOWN) != 0);
        if (swapTrigger) { sideSwapPad->state.dpad &= ~GAMEPAD_MASK_DOWN; }
#elif SIDE_SWAP_TRIGGER_MODE == 1
        swapTrigger = selectHeld && ((sideSwapPad->state.dpad & GAMEPAD_MASK_UP) != 0);
        if (swapTrigger) { sideSwapPad->state.dpad &= ~GAMEPAD_MASK_UP; }
#elif SIDE_SWAP_TRIGGER_MODE == 2
        swapTrigger = selectHeld && ((sideSwapPad->state.buttons & GAMEPAD_MASK_L3) != 0);
        if (swapTrigger) { sideSwapPad->state.buttons &= ~GAMEPAD_MASK_L3; }
#elif SIDE_SWAP_TRIGGER_MODE == 3
        swapTrigger = selectHeld && ((sideSwapPad->state.buttons & GAMEPAD_MASK_R3) != 0);
        if (swapTrigger) { sideSwapPad->state.buttons &= ~GAMEPAD_MASK_R3; }
#elif SIDE_SWAP_TRIGGER_MODE == 4
        if (SIDE_SWAP_GPIO_PIN >= 0 && SIDE_SWAP_GPIO_PIN <= 29) {
            swapTrigger = (gpio_get(SIDE_SWAP_GPIO_PIN) == 0);
        }
#endif

        if (!selectHeld) {
            swapConsumedSelect = false;
        }
        if (swapTrigger && !prevSwapTrigger && (nowMs - lastSwapToggleMs >= SIDE_SWAP_COOLDOWN_MS)) {
            toggleSideSwap();
            lastSwapToggleMs = nowMs;
            if (selectHeld) {
                swapConsumedSelect = true;
            }
        }
        prevSwapTrigger = swapTrigger;
#endif

        if (pressedMacro == -1) {
            activeMacroMirrored = sideP2Active;
        }
    }
    SideSwapDpadGuard sideSwapGuard{ sideSwapPad, sideSwapPad->state.dpad, sideP2Active, sideSwapHandled };
    // --- END PATCH_06_SIDE_SWAP PROCESS HOOK ---
"""
    body = text[proc_open + 1 : proc_close]

    patched_web_macro = False
    mask_var_pat = r"(uint32_t\s+macroButtonMask\s*=\s*[^;]+;)"
    if re.search(mask_var_pat, body):
        body = re.sub(
            mask_var_pat,
            lambda m: (
                m.group(1)
                + "\n    macroButtonMask = InputMacro::mirrorMacroMask(macroButtonMask, activeMacroMirrored);"
                + "\n    sideSwapHandled = true;"
            ),
            body,
            count=1,
        )
        patched_web_macro = True
    else:
        dl_pat = r"if\s*\(\s*([^)]*?&\s*GAMEPAD_MASK_DL[^)]*)\)\s*(gamepad->state\.dpad\s*\|=\s*GAMEPAD_MASK_LEFT\s*;)"
        dr_pat = r"if\s*\(\s*([^)]*?&\s*GAMEPAD_MASK_DR[^)]*)\)\s*(gamepad->state\.dpad\s*\|=\s*GAMEPAD_MASK_RIGHT\s*;)"
        if re.search(dl_pat, body) and re.search(dr_pat, body):
            body = re.sub(
                dl_pat,
                lambda m: (
                    f"if ({m.group(1)}) {{ "
                    "gamepad->state.dpad |= (activeMacroMirrored ? GAMEPAD_MASK_RIGHT : GAMEPAD_MASK_LEFT); "
                    "sideSwapHandled = true; }"
                ),
                body,
            )
            body = re.sub(
                dr_pat,
                lambda m: (
                    f"if ({m.group(1)}) {{ "
                    "gamepad->state.dpad |= (activeMacroMirrored ? GAMEPAD_MASK_LEFT : GAMEPAD_MASK_RIGHT); "
                    "sideSwapHandled = true; }"
                ),
                body,
            )
            patched_web_macro = True

    if not patched_web_macro:
        print("[WARN] Standard Web-UI macroButtonMask-Muster nicht direkt gefunden; nutze RAII-Fallback.")

    for select_flag in ("selectComboUsed", "bankComboUsed", "comboTriggered", "selectUsedForCombo"):
        if select_flag in body:
            body = re.sub(
                rf"(?m)^(\s*)(if\s*\([^)]*{select_flag})",
                lambda m: (
                    f"{m.group(1)}if (InputMacro::wasSideSwapTriggeredWithSelect()) {{ {select_flag} = true; }}\n"
                    f"{m.group(1)}{m.group(2)}"
                ),
                body,
                count=1,
            )
            print(f"[OK] Patch-03 Select-Konfliktschutz verknuepft mit '{select_flag}'.")
            break

    updated = text[: proc_open + 1] + proc_top_inject + body + text[proc_close:]
    SRC_MACRO.write_text(updated, encoding="utf-8")
    print("[OK] src/addons/input_macro.cpp gepatcht.")


def patch_oled_cpp(oled_mode: int) -> None:
    if oled_mode == 0:
        print("[SKIP] OLED-Anzeige fuer Patch 06 deaktiviert (--oled-mode off).")
        return

    text = SRC_OLED.read_text(encoding="utf-8")
    if "PATCH_06_SIDE_SWAP_OLED" in text:
        print("[SKIP] ButtonLayoutScreen.cpp bereits gepatcht.")
        return

    includes = []
    if '#include "addons/input_macro.h"' not in text:
        includes.append('#include "addons/input_macro.h"')
    if '#include "helper.h"' not in text:
        includes.append('#include "helper.h"')
    if includes:
        text = "\n".join(includes) + "\n" + text

    _, draw_close = find_function_body_bounds(text, r"void\s+ButtonLayoutScreen::drawScreen\s*\(\s*\)\s*\{")

    badge_snippet = ""
    if oled_mode == 1:
        badge_snippet = '        getRenderer()->drawText(18, 7, p2 ? "<P2" : "P1>", p2);\n'
    elif oled_mode == 2:
        badge_snippet = '        getRenderer()->drawText(18, 0, p2 ? "<P2" : "P1>", p2);\n'

    oled_inject = f"""
    // --- PATCH_06_SIDE_SWAP_OLED ---
    {{
        const bool p2 = InputMacro::isSideP2();
{badge_snippet}        if (getMillis() < InputMacro::getSideSwapBannerUntil()) {{
            getRenderer()->drawRectangle(14, 21, 112, 34, 1, 1);
            getRenderer()->drawText(3, 3, p2 ? "[ << SIDE: P2 ]" : "[ >> SIDE: P1 ]", true);
        }}
    }}
    // --- END PATCH_06_SIDE_SWAP_OLED ---
"""

    updated = text[:draw_close] + oled_inject + text[draw_close:]
    SRC_OLED.write_text(updated, encoding="utf-8")
    print("[OK] src/display/ui/screens/ButtonLayoutScreen.cpp gepatcht.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Patch 06: Live P1/P2 Quick-Side-Swap")
    parser.add_argument("--trigger", choices=TRIGGER_MODES.keys(), default="SLIDER_PIN")
    parser.add_argument("--gpio-pin", type=int, default=8)
    parser.add_argument("--oled-mode", choices=OLED_MODES.keys(), default="bottom-right")
    parser.add_argument("--banner-ms", type=int, default=2000)
    parser.add_argument("--board", default="", help="Board-Ordner aus configs/ (kommagetrennt)")
    parser.add_argument("--guard-boardconfig", action="store_true")
    parser.add_argument("--allow-hw-conflict", action="store_true")
    args = parser.parse_args()

    needs_pin = args.trigger in ("GPIO_PIN", "SLIDER_PIN", "SLIDER_PIN_INV")
    if needs_pin and not (0 <= args.gpio_pin <= 29):
        sys.exit(f"[ERR] Bei --trigger {args.trigger} muss --gpio-pin zwischen 0 und 29 liegen.")

    if needs_pin and args.guard_boardconfig:
        guard_board_configs(args.board, args.gpio_pin, args.allow_hw_conflict)

    patch_header(TRIGGER_MODES[args.trigger], args.gpio_pin, args.banner_ms)
    patch_macro_cpp()
    patch_oled_cpp(OLED_MODES[args.oled_mode])
    print(
        f"[DONE] Patch 06 aktiv (trigger={args.trigger}, gpio={args.gpio_pin}, "
        f"oled={args.oled_mode}, guard={args.guard_boardconfig})."
    )


if __name__ == "__main__":
    main()
