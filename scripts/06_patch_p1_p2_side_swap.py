#!/usr/bin/env python3
"""
patch_06_p1_p2_side_swap.py - Live P1/P2 Quick-Side-Swap fuer GP2040-CE (RAM-only, 0 Byte EEPROM).

Spiegelt Makro-Richtungen (GAMEPAD_MASK_DL <-> GAMEPAD_MASK_DR bzw. LEFT <-> RIGHT)
zur Laufzeit ueber einen Slider-Schalter (SLIDER_PIN), Taster (GPIO_PIN) oder Hotkey (COMBO),
ohne den EEPROM-Speicher oder config.proto zu veraendern.

Aufgaben (alle Schritte sind idempotent):
  1. Erzeugt headers/addons/side_swap.h (lock-freier RuntimeState fuer Core 0 & Core 1).
  2. Patcht src/addons/input_macro.cpp (Live-Update + horizontale Spiegelung von Makro-Masken).
  3. Patcht optional src/display/ui/screens/ButtonLayoutScreen.cpp fuer das P1/P2-OLED-Badge
     (Standard: bottom-right, Zeile 7 Spalte 18) und das kurze Umschalt-Banner.
  4. Bereinigt optional configs/<Board>/BoardConfig.h (--guard-boardconfig), indem der
     gewaehlte GPIO_PIN_<NN> sicher auf GpioAction::NONE gesetzt wird und CYW43-Pins
     auf dem Pico 2 W geschuetzt werden.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from string import Template

INC_START = "// === PATCH_06_SIDE_SWAP_INC_START ==="
INC_END = "// === PATCH_06_SIDE_SWAP_INC_END ==="
UPD_START = "// === PATCH_06_SIDE_SWAP_UPDATE_START ==="
UPD_END = "// === PATCH_06_SIDE_SWAP_UPDATE_END ==="
OLED_INC_START = "// === PATCH_06_SIDE_SWAP_OLED_INC_START ==="
OLED_INC_END = "// === PATCH_06_SIDE_SWAP_OLED_INC_END ==="
OLED_DRAW_START = "// === PATCH_06_SIDE_SWAP_OLED_DRAW_START ==="
OLED_DRAW_END = "// === PATCH_06_SIDE_SWAP_OLED_DRAW_END ==="
GUARD_COMMENT = "// [PATCH_06_SIDE_SWAP_GUARD]"

CYW43_RESERVED_PINS = (23, 24, 25, 29)

TRIGGER_MODES = {
    "SLIDER_PIN": "SIDE_SWAP_TRIGGER_SLIDER_PIN",
    "GPIO_PIN": "SIDE_SWAP_TRIGGER_GPIO_PIN",
    "COMBO": "SIDE_SWAP_TRIGGER_COMBO",
    "HOTKEY": "SIDE_SWAP_TRIGGER_COMBO",
}

OLED_MODES = {
    "bottom-right": "SIDE_SWAP_OLED_BOTTOM_RIGHT",
    "top-right": "SIDE_SWAP_OLED_TOP_RIGHT",
    "top-left": "SIDE_SWAP_OLED_TOP_LEFT",
    "bottom-left": "SIDE_SWAP_OLED_BOTTOM_LEFT",
    "banner-only": "SIDE_SWAP_OLED_BANNER_ONLY",
    "off": "SIDE_SWAP_OLED_OFF",
    "none": "SIDE_SWAP_OLED_OFF",
}

SIDE_SWAP_HEADER_TEMPLATE = Template("""#ifndef _GP2040_PATCH_06_SIDE_SWAP_H_
#define _GP2040_PATCH_06_SIDE_SWAP_H_

#include <atomic>
#include <cstdint>
#include "gamepad.h"
#include "hardware/gpio.h"
#include "pico/time.h"

#define SIDE_SWAP_TRIGGER_SLIDER_PIN 1
#define SIDE_SWAP_TRIGGER_GPIO_PIN   2
#define SIDE_SWAP_TRIGGER_COMBO      3

#define SIDE_SWAP_OLED_OFF           0
#define SIDE_SWAP_OLED_BOTTOM_RIGHT  1
#define SIDE_SWAP_OLED_TOP_RIGHT     2
#define SIDE_SWAP_OLED_TOP_LEFT      3
#define SIDE_SWAP_OLED_BOTTOM_LEFT   4
#define SIDE_SWAP_OLED_BANNER_ONLY   5

#ifndef SIDE_SWAP_TRIGGER_MODE
#define SIDE_SWAP_TRIGGER_MODE $trigger_macro
#endif

#ifndef SIDE_SWAP_GPIO_PIN
#define SIDE_SWAP_GPIO_PIN $gpio_pin
#endif

#ifndef SIDE_SWAP_DEBOUNCE_MS
#define SIDE_SWAP_DEBOUNCE_MS ${debounce_ms}u
#endif

#ifndef SIDE_SWAP_BANNER_MS
#define SIDE_SWAP_BANNER_MS ${banner_ms}u
#endif

#ifndef SIDE_SWAP_OLED_MODE
#define SIDE_SWAP_OLED_MODE $oled_macro
#endif

namespace SideSwap {

struct RuntimeState {
    std::atomic<bool> p2Mirrored{false};
    std::atomic<uint32_t> bannerUntilMs{0u};
    bool initialized = false;
    bool lastRawActive = false;
    bool debouncedActive = false;
    uint32_t lastEdgeMs = 0u;
    bool lastComboHeld = false;
};

inline RuntimeState& state() {
    static RuntimeState s{};
    return s;
}

inline bool isP2Mirrored() {
    return state().p2Mirrored.load(std::memory_order_relaxed);
}

inline bool isBannerActive(uint32_t nowMs) {
    const uint32_t untilMs = state().bannerUntilMs.load(std::memory_order_relaxed);
    if (untilMs == 0u) {
        return false;
    }
    return static_cast<int32_t>(untilMs - nowMs) > 0;
}

inline void setP2Mirrored(bool mirrored, uint32_t nowMs, bool showBanner = true) {
    RuntimeState& st = state();
    const bool prev = st.p2Mirrored.exchange(mirrored, std::memory_order_relaxed);
    if (showBanner && prev != mirrored) {
        const uint32_t expiry = nowMs + SIDE_SWAP_BANNER_MS;
        st.bannerUntilMs.store((expiry == 0u) ? 1u : expiry, std::memory_order_relaxed);
    }
}

inline void toggleP2Mirrored(uint32_t nowMs) {
    setP2Mirrored(!isP2Mirrored(), nowMs, true);
}

inline void initHardware(uint32_t nowMs) {
    RuntimeState& st = state();
    if (st.initialized) {
        return;
    }
    st.initialized = true;

#if (SIDE_SWAP_TRIGGER_MODE == SIDE_SWAP_TRIGGER_SLIDER_PIN) || (SIDE_SWAP_TRIGGER_MODE == SIDE_SWAP_TRIGGER_GPIO_PIN)
#if (SIDE_SWAP_GPIO_PIN >= 0) && (SIDE_SWAP_GPIO_PIN <= 29)
    gpio_init(SIDE_SWAP_GPIO_PIN);
    gpio_set_dir(SIDE_SWAP_GPIO_PIN, GPIO_IN);
    gpio_pull_up(SIDE_SWAP_GPIO_PIN);

    const bool activeNow = !gpio_get(SIDE_SWAP_GPIO_PIN);
    st.lastRawActive = activeNow;
    st.debouncedActive = activeNow;
    st.lastEdgeMs = nowMs;

#if (SIDE_SWAP_TRIGGER_MODE == SIDE_SWAP_TRIGGER_SLIDER_PIN)
    // Startzustand des Sliders uebernehmen, ohne direkt beim Boot ein Banner einzublenden
    st.p2Mirrored.store(activeNow, std::memory_order_relaxed);
#endif
#else
    (void)nowMs;
#endif
#else
    (void)nowMs;
#endif
}

inline void update(Gamepad* rawGamepad = nullptr) {
    const uint32_t nowMs = to_ms_since_boot(get_absolute_time());
    initHardware(nowMs);
    RuntimeState& st = state();

#if (SIDE_SWAP_TRIGGER_MODE == SIDE_SWAP_TRIGGER_SLIDER_PIN) || (SIDE_SWAP_TRIGGER_MODE == SIDE_SWAP_TRIGGER_GPIO_PIN)
#if (SIDE_SWAP_GPIO_PIN >= 0) && (SIDE_SWAP_GPIO_PIN <= 29)
    const bool rawActive = !gpio_get(SIDE_SWAP_GPIO_PIN);
    if (rawActive != st.lastRawActive) {
        st.lastRawActive = rawActive;
        st.lastEdgeMs = nowMs;
    } else if ((nowMs - st.lastEdgeMs) >= SIDE_SWAP_DEBOUNCE_MS) {
        if (rawActive != st.debouncedActive) {
            st.debouncedActive = rawActive;
#if (SIDE_SWAP_TRIGGER_MODE == SIDE_SWAP_TRIGGER_SLIDER_PIN)
            setP2Mirrored(rawActive, nowMs, true);
#else
            if (rawActive) {
                toggleP2Mirrored(nowMs);
            }
#endif
        }
    }
#endif
    (void)rawGamepad;
#elif (SIDE_SWAP_TRIGGER_MODE == SIDE_SWAP_TRIGGER_COMBO)
    if (rawGamepad != nullptr) {
        const bool selectHeld = (rawGamepad->state.buttons & GAMEPAD_MASK_S1) != 0u;
        const bool leftHeld = (rawGamepad->state.dpad & GAMEPAD_MASK_LEFT) != 0u;
        const bool rightHeld = (rawGamepad->state.dpad & GAMEPAD_MASK_RIGHT) != 0u;
        const bool comboHeld = selectHeld && (leftHeld ^ rightHeld);
        if (comboHeld && !st.lastComboHeld) {
            setP2Mirrored(rightHeld, nowMs, true);
        }
        st.lastComboHeld = comboHeld;
    }
#else
    (void)rawGamepad;
#endif
}

inline uint8_t mirrorDpad(uint8_t dpad) {
    if (!isP2Mirrored()) {
        return dpad;
    }
    const bool hasLeft = (dpad & GAMEPAD_MASK_LEFT) != 0u;
    const bool hasRight = (dpad & GAMEPAD_MASK_RIGHT) != 0u;
    uint8_t out = static_cast<uint8_t>(dpad & ~(GAMEPAD_MASK_LEFT | GAMEPAD_MASK_RIGHT));
    if (hasLeft) {
        out |= GAMEPAD_MASK_RIGHT;
    }
    if (hasRight) {
        out |= GAMEPAD_MASK_LEFT;
    }
    return out;
}

inline uint32_t mirrorMacroMask(uint32_t mask) {
    if (!isP2Mirrored()) {
        return mask;
    }
#if defined(GAMEPAD_MASK_DL) && defined(GAMEPAD_MASK_DR)
    const bool hasLeft = (mask & GAMEPAD_MASK_DL) != 0u;
    const bool hasRight = (mask & GAMEPAD_MASK_DR) != 0u;
    uint32_t out = mask & ~(static_cast<uint32_t>(GAMEPAD_MASK_DL) | static_cast<uint32_t>(GAMEPAD_MASK_DR));
    if (hasLeft) {
        out |= static_cast<uint32_t>(GAMEPAD_MASK_DR);
    }
    if (hasRight) {
        out |= static_cast<uint32_t>(GAMEPAD_MASK_DL);
    }
    return out;
#else
    return mask;
#endif
}

} // namespace SideSwap

#endif // _GP2040_PATCH_06_SIDE_SWAP_H_
""")

OLED_INC_TEMPLATE = Template("""$inc_start
#if defined(__has_include)
#if __has_include("addons/side_swap.h")
#include "addons/side_swap.h"
#include "pico/time.h"
#define PATCH_06_SIDE_SWAP_OLED_AVAILABLE 1
#endif
#endif
$inc_end""")

OLED_DRAW_TEMPLATE = Template("""    $draw_start
#if defined(PATCH_06_SIDE_SWAP_OLED_AVAILABLE) && (SIDE_SWAP_OLED_MODE != SIDE_SWAP_OLED_OFF)
    {
        auto* ssRenderer = getRenderer();
        if (ssRenderer != nullptr) {
            const uint32_t ssNowMs = to_ms_since_boot(get_absolute_time());
            const bool ssMirrored = SideSwap::isP2Mirrored();
            const char* ssTag = ssMirrored ? "P2" : "P1";

#if (SIDE_SWAP_OLED_MODE == SIDE_SWAP_OLED_BOTTOM_RIGHT)
            ssRenderer->drawText(18, 7, ssTag, ssMirrored);
#elif (SIDE_SWAP_OLED_MODE == SIDE_SWAP_OLED_TOP_RIGHT)
            ssRenderer->drawText(18, 0, ssTag, ssMirrored);
#elif (SIDE_SWAP_OLED_MODE == SIDE_SWAP_OLED_TOP_LEFT)
            ssRenderer->drawText(0, 0, ssTag, ssMirrored);
#elif (SIDE_SWAP_OLED_MODE == SIDE_SWAP_OLED_BOTTOM_LEFT)
            ssRenderer->drawText(0, 7, ssTag, ssMirrored);
#endif

            if (SideSwap::isBannerActive(ssNowMs)) {
                if (ssMirrored) {
                    ssRenderer->drawText(2, 3, "  SIDE SWAP: P2  ", true);
                    ssRenderer->drawText(2, 4, "  MAKRO MIRROR   ", true);
                } else {
                    ssRenderer->drawText(2, 3, "  SIDE SWAP: P1  ", true);
                    ssRenderer->drawText(2, 4, "  MAKRO NORMAL   ", true);
                }
            }
        }
    }
#endif
    $draw_end""")


def parse_bool(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in ("1", "true", "yes", "y", "on"):
        return True
    if normalized in ("0", "false", "no", "n", "off"):
        return False
    raise argparse.ArgumentTypeError(f"Ungueltiger boolescher Wert: {value}")


def detect_repo_root(explicit_root: str | None) -> Path:
    if explicit_root:
        return Path(explicit_root).resolve()
    script_parent = Path(__file__).resolve().parent.parent
    if (script_parent / "CMakeLists.txt").exists():
        return script_parent
    cwd = Path.cwd().resolve()
    if (cwd / "CMakeLists.txt").exists():
        return cwd
    return script_parent


def write_file_report(path: Path, content: str, root: Path, dry_run: bool) -> None:
    existed = path.exists()
    if existed and path.read_text(encoding="utf-8") == content:
        print(f"[SKIP] Unveraendert: {path.relative_to(root)}")
        return
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    action = "DRY-RUN" if dry_run else ("Aktualisiert" if existed else "Erstellt")
    print(f"[OK]   {action}: {path.relative_to(root)}")


def replace_or_insert_block(
    text: str, marker_start: str, marker_end: str, block: str
) -> tuple[str, bool]:
    if marker_start in text and marker_end in text:
        before = text.split(marker_start, 1)[0]
        after = text.split(marker_end, 1)[1].lstrip("\r\n")
        updated = f"{before}{block}\n{after}" if after else f"{before}{block}"
        return updated, True
    return text, False


def find_matching_brace(text: str, open_brace_idx: int) -> int:
    """Findet die passende schliessende '}' unter Ignorieren von Strings und Kommentaren."""
    depth = 0
    i = open_brace_idx
    n = len(text)
    in_line_comment = False
    in_block_comment = False
    in_string = False
    in_char = False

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
            if ch == "\\":
                i += 1
            elif ch == '"':
                in_string = False
        elif in_char:
            if ch == "\\":
                i += 1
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
                    return i
        i += 1

    return -1


def wrap_button_mask_reads(body: str) -> tuple[str, int]:
    """
    Umschliesst lesende Zugriffe auf *.buttonMask / *->buttonMask mit
    SideSwap::mirrorMacroMask(...), ohne Zuweisungen, Kommentare oder
    bereits gewrappte Ausdruecke anzufassen.
    """
    expr_pattern = re.compile(
        r"(?<!SideSwap::mirrorMacroMask\()"
        r"(\b[A-Za-z_]\w*(?:(?:\.|->)[A-Za-z_]\w*|\[[^\]\n;]+\])*(?:\.|->)buttonMask\b)"
        r"(?!\s*(?:=(?!=)|[+\-*/%&|^]=))"
    )
    count = 0
    out_lines: list[str] = []

    for line in body.splitlines(keepends=True):
        comment_idx = line.find("//")
        code_part = line[:comment_idx] if comment_idx != -1 else line
        comment_part = line[comment_idx:] if comment_idx != -1 else ""

        if "SideSwap::mirrorMacroMask(" in code_part:
            out_lines.append(line)
            continue

        new_code, n = expr_pattern.subn(r"SideSwap::mirrorMacroMask(\1)", code_part)
        count += n
        out_lines.append(new_code + comment_part)

    return "".join(out_lines), count


def patch_input_macro(root: Path, dry_run: bool) -> bool:
    macro_file = root / "src" / "addons" / "input_macro.cpp"
    if not macro_file.exists():
        print(f"[FEHLER] Nicht gefunden: {macro_file}", file=sys.stderr)
        return False

    original = macro_file.read_text(encoding="utf-8")
    text = original

    # 1. Header einbinden
    inc_block = f'{INC_START}\n#include "addons/side_swap.h"\n{INC_END}'
    text, replaced_inc = replace_or_insert_block(text, INC_START, INC_END, inc_block)
    if not replaced_inc and '#include "addons/side_swap.h"' not in text:
        inc_matches = list(re.finditer(r'^#include\s+[<"][^>"]+[>"]\s*$', text, flags=re.MULTILINE))
        if inc_matches:
            pos = inc_matches[-1].end()
            text = f"{text[:pos]}\n{inc_block}{text[pos:]}"
        else:
            text = f"{inc_block}\n\n{text}"

    # 2. InputMacro::process() finden
    proc_match = re.search(r"void\s+InputMacro::process\s*\(\s*\)\s*\{", text)
    if not proc_match:
        print("[FEHLER] InputMacro::process() in src/addons/input_macro.cpp nicht gefunden.", file=sys.stderr)
        return False

    open_brace = proc_match.end() - 1
    close_brace = find_matching_brace(text, open_brace)
    if close_brace == -1:
        print("[FEHLER] Ende von InputMacro::process() nicht erkannt.", file=sys.stderr)
        return False

    proc_body = text[open_brace + 1 : close_brace]

    # 2a. SideSwap::update(...) am Anfang von InputMacro::process() einhaengen
    upd_block = (
        f"    {UPD_START}\n"
        f"    SideSwap::update(Storage::getInstance().GetGamepad());\n"
        f"    {UPD_END}"
    )
    if UPD_START in proc_body and UPD_END in proc_body:
        before_u = proc_body.split(UPD_START, 1)[0].rstrip(" \t")
        after_u = proc_body.split(UPD_END, 1)[1].lstrip("\r\n")
        proc_body = f"{before_u}{upd_block}\n{after_u}"
    else:
        stripped_body = proc_body.lstrip("\r\n")
        proc_body = f"\n{upd_block}\n{stripped_body}"

    # 2b. Alle lesenden .buttonMask / ->buttonMask Zugriffe in InputMacro::process() spiegeln
    proc_body, wrapped_count = wrap_button_mask_reads(proc_body)

    text = text[: open_brace + 1] + proc_body + text[close_brace:]

    # Fallback: Falls buttonMask nur in Hilfsfunktionen ausserhalb von process() liegt
    already_mirrored = "SideSwap::mirrorMacroMask(" in text
    if not already_mirrored:
        text, fallback_count = wrap_button_mask_reads(text)
        wrapped_count += fallback_count
        already_mirrored = "SideSwap::mirrorMacroMask(" in text

    if not already_mirrored:
        print(
            "[WARN] Kein .buttonMask-Zugriff in src/addons/input_macro.cpp gefunden - "
            "Makro-Spiegelung bitte pruefen."
        )

    if text == original:
        print("[SKIP] Unveraendert: src/addons/input_macro.cpp")
        return True

    if not dry_run:
        macro_file.write_text(text, encoding="utf-8")
    tag = "DRY-RUN" if dry_run else "Gepatcht"
    print(f"[OK]   {tag}: src/addons/input_macro.cpp (SideSwap::update + {wrapped_count} neue Mirror-Stellen)")
    return True


def patch_button_layout_screen(root: Path, oled_mode: str, dry_run: bool) -> None:
    screen_file = root / "src" / "display" / "ui" / "screens" / "ButtonLayoutScreen.cpp"
    if not screen_file.exists():
        print("[WARN] src/display/ui/screens/ButtonLayoutScreen.cpp nicht gefunden - OLED-Patch uebersprungen.")
        return

    original = screen_file.read_text(encoding="utf-8")
    text = original

    inc_block = OLED_INC_TEMPLATE.substitute(inc_start=OLED_INC_START, inc_end=OLED_INC_END)
    text, replaced_inc = replace_or_insert_block(text, OLED_INC_START, OLED_INC_END, inc_block)
    if not replaced_inc:
        inc_matches = list(re.finditer(r'^#include\s+[<"][^>"]+[>"]\s*$', text, flags=re.MULTILINE))
        if inc_matches:
            pos = inc_matches[-1].end()
            text = f"{text[:pos]}\n\n{inc_block}{text[pos:]}"
        else:
            text = f"{inc_block}\n\n{text}"

    draw_block = OLED_DRAW_TEMPLATE.substitute(draw_start=OLED_DRAW_START, draw_end=OLED_DRAW_END)
    if OLED_DRAW_START in text and OLED_DRAW_END in text:
        before = text.split(OLED_DRAW_START, 1)[0].rstrip(" \t")
        after = text.split(OLED_DRAW_END, 1)[1].lstrip("\r\n")
        text = f"{before}{draw_block}\n{after}"
    else:
        fn_match = re.search(r"void\s+ButtonLayoutScreen::drawScreen\s*\(\s*\)\s*\{", text)
        if not fn_match:
            print("[WARN] ButtonLayoutScreen::drawScreen() nicht gefunden - OLED-Draw-Hook uebersprungen.")
            return
        open_brace = fn_match.end() - 1
        close_brace = find_matching_brace(text, open_brace)
        if close_brace == -1:
            print("[WARN] Ende von ButtonLayoutScreen::drawScreen() nicht erkannt - OLED-Draw-Hook uebersprungen.")
            return
        text = f"{text[:close_brace].rstrip()}\n\n{draw_block}\n{text[close_brace:]}"

    if text == original:
        print("[SKIP] Unveraendert: src/display/ui/screens/ButtonLayoutScreen.cpp")
        return

    if not dry_run:
        screen_file.write_text(text, encoding="utf-8")
    tag = "DRY-RUN" if dry_run else "Gepatcht"
    print(f"[OK]   {tag}: src/display/ui/screens/ButtonLayoutScreen.cpp (OLED-Modus={oled_mode})")


def guard_board_config(
    root: Path, board_name: str | None, board_dir_arg: str | None, gpio_pin: int, dry_run: bool
) -> bool:
    if gpio_pin < 0:
        return True

    board_hint = (board_name or board_dir_arg or "").lower()
    if "pico2w" in board_hint or "pico2_w" in board_hint:
        if gpio_pin > 28 or gpio_pin in CYW43_RESERVED_PINS:
            print(
                f"[FEHLER] GPIO {gpio_pin} ist auf dem Pico 2 W ungueltig oder durch CYW43 "
                f"{CYW43_RESERVED_PINS} reserviert.",
                file=sys.stderr,
            )
            return False

    if board_dir_arg:
        cfg_file = root / board_dir_arg / "BoardConfig.h"
    elif board_name:
        cfg_file = root / "configs" / board_name / "BoardConfig.h"
    else:
        print("[INFO] Kein --board angegeben - BoardConfig.h-Guard uebersprungen.")
        return True

    if not cfg_file.exists():
        print(f"[WARN] BoardConfig.h nicht gefunden: {cfg_file.relative_to(root)}")
        return True

    original = cfg_file.read_text(encoding="utf-8")

    # 1. Kritische Peripherie-Konflikte (I2C, SPI, USB Host, LEDs) pruefen
    periph_pattern = re.compile(
        r"^\s*#define\s+((?:I2C\d?_PIN_(?:SDA|SCL)|SPI\d?_PIN_\w+|USB_PERIPHERAL_PIN_\w+|BOARD_LEDS_PIN))\s+"
        + str(gpio_pin)
        + r"\b",
        flags=re.MULTILINE,
    )
    for match in periph_pattern.finditer(original):
        print(
            f"[WARN] Konflikt in {cfg_file.relative_to(root)}: {match.group(1)} nutzt ebenfalls GPIO {gpio_pin}!",
            file=sys.stderr,
        )

    # 2. GPIO_PIN_<NN> in BoardConfig.h auf GpioAction::NONE bereinigen (verhindert Doppelbelegung)
    pin_macro = f"GPIO_PIN_{gpio_pin:02d}"
    pin_line_pattern = re.compile(
        rf"^(?P<indent>[ \t]*)#define\s+{pin_macro}\s+(?P<val>[^\r\n/]+?)(?P<tail>[ \t]*(?://.*)?)$",
        flags=re.MULTILINE,
    )

    changed = False

    def _guard_repl(m: re.Match[str]) -> str:
        nonlocal changed
        val = m.group("val").strip()
        if val in ("GpioAction::NONE", "-1"):
            return m.group(0)
        changed = True
        return f"{m.group('indent')}#define {pin_macro} GpioAction::NONE {GUARD_COMMENT} (vorher: {val})"

    updated = pin_line_pattern.sub(_guard_repl, original)

    if not changed:
        print(f"[SKIP] BoardConfig.h bereits konfliktfrei ({pin_macro}): {cfg_file.relative_to(root)}")
        return True

    if not dry_run:
        cfg_file.write_text(updated, encoding="utf-8")
    tag = "DRY-RUN" if dry_run else "Bereinigt"
    print(f"[OK]   {tag}: {cfg_file.relative_to(root)} ({pin_macro} -> GpioAction::NONE)")
    return True


def parse_args(argv: list[str]) -> argparse.Namespace:
    default_board = os.environ.get("TARGET_BOARD") or os.environ.get("BOARD") or None
    default_trigger = (os.environ.get("SIDE_SWAP_TRIGGER") or "SLIDER_PIN").strip() or "SLIDER_PIN"
    raw_env_pin = os.environ.get("SIDE_SWAP_GPIO_PIN", "").strip()
    default_pin = int(raw_env_pin) if raw_env_pin else 8
    default_oled = (os.environ.get("SIDE_SWAP_OLED_MODE") or "bottom-right").strip() or "bottom-right"
    raw_env_guard = os.environ.get("SIDE_SWAP_GUARD_BOARDCONFIG", "").strip()
    default_guard = parse_bool(raw_env_guard) if raw_env_guard else False

    parser = argparse.ArgumentParser(
        description="Patch 06: Live P1/P2 Quick-Side-Swap (RAM-only, 0 Byte EEPROM) fuer GP2040-CE."
    )
    parser.add_argument("--root", default=None, help="Pfad zum Repository-Root (Standard: automatisch erkannt).")
    parser.add_argument("--board", "--boards", dest="board", default=default_board, help="Ziel-Board (z. B. FlatboxRev4, Haute42COSMOX, Pico2W).")
    parser.add_argument("--board-dir", default=None, help="Optionaler relativer Board-Ordner (z. B. configs/Pico2W).")
    parser.add_argument("--trigger", default=default_trigger, help="Trigger-Typ: SLIDER_PIN, GPIO_PIN oder COMBO.")
    parser.add_argument("--gpio-pin", "--pin", dest="gpio_pin", type=int, default=default_pin, help="GPIO-Pin (0-29, -1 zum Deaktivieren).")
    parser.add_argument("--oled-mode", default=default_oled, help="OLED-Modus: bottom-right, top-right, top-left, bottom-left, banner-only, off.")
    parser.add_argument(
        "--guard-boardconfig",
        nargs="?",
        const=True,
        default=default_guard,
        type=parse_bool,
        help="Bereinigt GPIO_PIN_<NN> in configs/<Board>/BoardConfig.h auf GpioAction::NONE.",
    )
    parser.add_argument("--no-guard-boardconfig", dest="guard_boardconfig", action="store_false", help="BoardConfig.h-Guard deaktivieren.")
    parser.add_argument("--debounce-ms", type=int, default=35, help="Entprellzeit in ms (Standard: 35).")
    parser.add_argument("--banner-ms", type=int, default=1500, help="Anzeigedauer des OLED-Umschalt-Banners in ms (Standard: 1500).")
    parser.add_argument("--skip-oled", action="store_true", help="ButtonLayoutScreen.cpp nicht patchen.")
    parser.add_argument("--dry-run", action="store_true", help="Zeigt geplante Aenderungen an, ohne Dateien zu schreiben.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])

    trigger_key = args.trigger.strip().upper()
    if trigger_key not in TRIGGER_MODES:
        print(f"[FEHLER] Ungueltiger --trigger '{args.trigger}'. Erlaubt: {', '.join(TRIGGER_MODES)}", file=sys.stderr)
        return 1

    oled_key = args.oled_mode.strip().lower()
    if oled_key not in OLED_MODES:
        print(f"[FEHLER] Ungueltiger --oled-mode '{args.oled_mode}'. Erlaubt: {', '.join(OLED_MODES)}", file=sys.stderr)
        return 1

    if trigger_key in ("SLIDER_PIN", "GPIO_PIN") and not (-1 <= args.gpio_pin <= 29):
        print(f"[FEHLER] --gpio-pin muss zwischen -1 und 29 liegen (erhalten: {args.gpio_pin}).", file=sys.stderr)
        return 1

    if args.debounce_ms < 0 or args.banner_ms < 0:
        print("[FEHLER] --debounce-ms und --banner-ms duerfen nicht negativ sein.", file=sys.stderr)
        return 1

    root = detect_repo_root(args.root)

    print(f"=== Patch 06: Live P1/P2 Quick-Side-Swap ({'DRY-RUN' if args.dry_run else 'LIVE'}) ===")
    print(f"Repo-Root : {root}")
    print(f"Board     : {args.board or '(nicht angegeben)'}")
    print(f"Trigger   : {trigger_key} (GPIO {args.gpio_pin}, Debounce {args.debounce_ms} ms)")
    print(f"OLED-Mode : {oled_key} (Banner {args.banner_ms} ms)")
    print(f"Guard     : {'aktiv' if args.guard_boardconfig else 'aus'}")

    if args.guard_boardconfig:
        if not guard_board_config(root, args.board, args.board_dir, args.gpio_pin, args.dry_run):
            return 1

    header_content = SIDE_SWAP_HEADER_TEMPLATE.substitute(
        trigger_macro=TRIGGER_MODES[trigger_key],
        gpio_pin=args.gpio_pin,
        debounce_ms=args.debounce_ms,
        banner_ms=args.banner_ms,
        oled_macro=OLED_MODES[oled_key],
    )
    write_file_report(root / "headers" / "addons" / "side_swap.h", header_content, root, args.dry_run)

    if not patch_input_macro(root, args.dry_run):
        return 1

    if not args.skip_oled and oled_key not in ("off", "none"):
        patch_button_layout_screen(root, oled_key, args.dry_run)

    print("=== Fertig ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
