#!/usr/bin/env python3
import json
import os
import sys
from pathlib import Path

DPAD_MAP = {
    "U": "GAMEPAD_MASK_UP",
    "UP": "GAMEPAD_MASK_UP",
    "D": "GAMEPAD_MASK_DOWN",
    "DOWN": "GAMEPAD_MASK_DOWN",
    "L": "GAMEPAD_MASK_LEFT",
    "B": "GAMEPAD_MASK_LEFT",
    "LEFT": "GAMEPAD_MASK_LEFT",
    "R": "GAMEPAD_MASK_RIGHT",
    "F": "GAMEPAD_MASK_RIGHT",
    "RIGHT": "GAMEPAD_MASK_RIGHT",
}

BUTTON_MAP = {
    "B1": "GAMEPAD_MASK_B1",
    "K1": "GAMEPAD_MASK_B1",
    "CROSS": "GAMEPAD_MASK_B1",
    "A": "GAMEPAD_MASK_B1",
    "B2": "GAMEPAD_MASK_B2",
    "K2": "GAMEPAD_MASK_B2",
    "CIRCLE": "GAMEPAD_MASK_B2",
    "B3": "GAMEPAD_MASK_B3",
    "P1": "GAMEPAD_MASK_B3",
    "SQUARE": "GAMEPAD_MASK_B3",
    "B4": "GAMEPAD_MASK_B4",
    "P2": "GAMEPAD_MASK_B4",
    "TRIANGLE": "GAMEPAD_MASK_B4",
    "L1": "GAMEPAD_MASK_L1",
    "LB": "GAMEPAD_MASK_L1",
    "R1": "GAMEPAD_MASK_R1",
    "RB": "GAMEPAD_MASK_R1",
    "L2": "GAMEPAD_MASK_L2",
    "LT": "GAMEPAD_MASK_L2",
    "R2": "GAMEPAD_MASK_R2",
    "RT": "GAMEPAD_MASK_R2",
    "S1": "GAMEPAD_MASK_S1",
    "SELECT": "GAMEPAD_MASK_S1",
    "SHARE": "GAMEPAD_MASK_S1",
    "S2": "GAMEPAD_MASK_S2",
    "START": "GAMEPAD_MASK_S2",
    "OPTIONS": "GAMEPAD_MASK_S2",
    "L3": "GAMEPAD_MASK_L3",
    "LS": "GAMEPAD_MASK_L3",
    "R3": "GAMEPAD_MASK_R3",
    "RS": "GAMEPAD_MASK_R3",
    "A1": "GAMEPAD_MASK_A1",
    "HOME": "GAMEPAD_MASK_A1",
    "PS": "GAMEPAD_MASK_A1",
    "A2": "GAMEPAD_MASK_A2",
    "TP": "GAMEPAD_MASK_A2",
}


def c_escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "")
    )


def frames_to_us(frames: int, fps: float) -> int:
    if not isinstance(frames, int) or isinstance(frames, bool) or frames < 0:
        raise ValueError(f"Ungueltiger Frame-Wert: {frames!r} (nur ganze Zahlen >= 0 erlaubt)")
    return int(round(frames * (1_000_000.0 / fps)))


def parse_masks(tokens, context: str, allow_dpad: bool = True):
    if not isinstance(tokens, list):
        raise ValueError(f"{context}: Liste erwartet, erhalten: {type(tokens).__name__}")
    dpad_exprs = []
    btn_exprs = []
    for raw in tokens:
        key = str(raw).strip().upper()
        if not key:
            continue
        if key in DPAD_MAP:
            if not allow_dpad:
                raise ValueError(f"{context}: Richtung '{raw}' ist im Trigger nicht erlaubt (nur Buttons).")
            expr = DPAD_MAP[key]
            if expr not in dpad_exprs:
                dpad_exprs.append(expr)
        elif key in BUTTON_MAP:
            expr = BUTTON_MAP[key]
            if expr not in btn_exprs:
                btn_exprs.append(expr)
        else:
            raise ValueError(f"{context}: Unbekannter Input '{raw}'")

    dpad_c = " | ".join(dpad_exprs) if dpad_exprs else "0"
    btn_c = " | ".join(btn_exprs) if btn_exprs else "0"
    return dpad_c, btn_c


def main() -> int:
    src_path = Path(os.environ.get("MACRO_BANKS_JSON", "macros/banks.json"))
    out_path = Path(os.environ.get("MACRO_BANKS_OUT", "headers/addons/hardcoded_macro_banks_data.h"))

    if not src_path.is_file():
        print(f"::error::Bank-JSON '{src_path}' nicht gefunden!", file=sys.stderr)
        return 1

    try:
        data = json.loads(src_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"::error::Ungueltiges JSON in '{src_path}': {exc}", file=sys.stderr)
        return 1

    fps = float(data.get("fps", 60))
    if fps <= 0:
        print(f"::error::Ungueltiger fps-Wert: {fps}", file=sys.stderr)
        return 1

    banks = data.get("banks", [])
    if not isinstance(banks, list) or not banks:
        print("::error::'banks' in JSON ist leer oder keine Liste!", file=sys.stderr)
        return 1

    lines = [
        "// AUTO-GENERATED FILE – DO NOT EDIT MANUALLY",
        f"// Source: {src_path.as_posix()} (FPS: {fps:g}, 1 Frame = {1_000_000.0 / fps:.3f} us)",
        "#pragma once",
        "",
        "#include <cstddef>",
        "#include <cstdint>",
        '#include "gamepad.h"',
        "",
        "namespace HardcodedMacroData {",
        "",
        "struct Step {",
        "    uint8_t dpadMask;",
        "    uint32_t buttonMask;",
        "    uint32_t holdUs;",
        "    uint32_t waitUs;",
        "};",
        "",
        "struct Slot {",
        "    const char* label;",
        "    uint32_t triggerButtonMask;",
        "    const Step* steps;",
        "    std::size_t stepCount;",
        "};",
        "",
        "struct Bank {",
        "    uint8_t id;",
        "    const char* name;",
        "    const char* oledTag;",
        "    const Slot* slots;",
        "    std::size_t slotCount;",
        "};",
        "",
    ]

    seen_ids = set()
    total_steps = 0
    summary_rows = []
    bank_entries = []

    for b_idx, bank in enumerate(banks):
        b_id = bank.get("id", b_idx + 1)
        if not isinstance(b_id, int) or b_id in seen_ids:
            raise ValueError(f"Bank #{b_idx}: Doppelte oder ungueltige Bank-ID '{b_id}'")
        seen_ids.add(b_id)

        b_name = str(bank.get("name", f"Bank {b_id}")).strip()
        oled_tag = str(bank.get("oled_tag", f"B{b_id}:{b_name[:6].upper()}")).strip()
        if len(oled_tag) > 16:
            print(f"::warning::oled_tag '{oled_tag}' ist laenger als 16 Zeichen (OLED 128x64 pruefen).")

        slots = bank.get("slots", [])
        if not isinstance(slots, list) or not slots:
            raise ValueError(f"Bank '{b_name}': Mindestens ein Slot erforderlich.")

        slot_entries = []
        for s_idx, slot in enumerate(slots):
            label = str(slot.get("label", f"Slot {s_idx + 1}")).strip()
            _, trig_btn_c = parse_masks(
                slot.get("trigger", []),
                f"Bank '{b_name}' / Slot '{label}' trigger",
                allow_dpad=False,
            )
            if trig_btn_c == "0":
                raise ValueError(f"Bank '{b_name}' / Slot '{label}': Trigger darf nicht leer sein.")

            steps = slot.get("steps", [])
            if not isinstance(steps, list) or not steps:
                raise ValueError(f"Bank '{b_name}' / Slot '{label}': Keine Steps definiert.")

            step_arr = f"kBank{b_id}_Slot{s_idx}_Steps"
            lines.append(f"static constexpr Step {step_arr}[] = {{")
            slot_frames = 0

            for st_idx, step in enumerate(steps):
                ctx = f"Bank '{b_name}' / Slot '{label}' / Step {st_idx}"
                dpad_c, btn_c = parse_masks(step.get("inputs", []), ctx, allow_dpad=True)
                hold_f = step.get("hold_frames", 1)
                wait_f = step.get("wait_frames", 0)
                hold_us = frames_to_us(hold_f, fps)
                wait_us = frames_to_us(wait_f, fps)
                slot_frames += hold_f + wait_f
                total_steps += 1
                lines.append(
                    f"    {{ static_cast<uint8_t>({dpad_c}), static_cast<uint32_t>({btn_c}), {hold_us}u, {wait_us}u }},"
                )

            lines.append("};")
            lines.append("")

            slot_entries.append(
                f'    {{ "{c_escape(label)}", static_cast<uint32_t>({trig_btn_c}), {step_arr}, sizeof({step_arr}) / sizeof({step_arr}[0]) }},'
            )
            summary_rows.append(
                f"  - Bank {b_id} ({oled_tag}) | {label:<16} | {len(steps):>2} Steps | {slot_frames:>3}f ({slot_frames * (1000.0 / fps):.1f} ms)"
            )

        slot_arr = f"kBank{b_id}_Slots"
        lines.append(f"static constexpr Slot {slot_arr}[] = {{")
        lines.extend(slot_entries)
        lines.append("};")
        lines.append("")

        bank_entries.append(
            f'    {{ {b_id}u, "{c_escape(b_name)}", "{c_escape(oled_tag)}", {slot_arr}, sizeof({slot_arr}) / sizeof({slot_arr}[0]) }},'
        )

    lines.append("static constexpr Bank kBanks[] = {")
    lines.extend(bank_entries)
    lines.append("};")
    lines.append("")
    lines.append("static constexpr std::size_t kBankCount = sizeof(kBanks) / sizeof(kBanks[0]);")
    lines.append("")
    lines.append("} // namespace HardcodedMacroData")
    lines.append("")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")

    print(f"Generiert: {out_path} ({len(banks)} Baenke, {total_steps} Steps, ~{total_steps * 16} B Flash-ROM, 0 B EEPROM)")
    for row in summary_rows:
        print(row)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ValueError as err:
        print(f"::error::{err}", file=sys.stderr)
        sys.exit(1)
