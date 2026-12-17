#!/usr/bin/env python3
"""
Patch: 10 Web-UI-Makro-Slots fuer GP2040-CE (inkl. Protobuf, C++, OLED & Web-UI).
Steuerbar ueber Umgebungsvariablen (Standard: 10 Makros):
  - MAX_MACROS         (Standard: 10)
  - MAX_MACRO_INPUTS   (optional, z. B. 20; leer = unveraendert)
  - EEPROM_SIZE_BYTES  (optional, z. B. 65536; nur aktiv wenn > 32768)
"""

import os
import re
import sys
from pathlib import Path

ROOT = Path(".")
TARGET_MACROS = int(os.environ.get("MAX_MACROS", "10").strip() or "10")
_raw_inputs = os.environ.get("MAX_MACRO_INPUTS", "").strip()
TARGET_INPUTS = int(_raw_inputs) if _raw_inputs.isdigit() and int(_raw_inputs) > 0 else None
_raw_eeprom = os.environ.get("EEPROM_SIZE_BYTES", "").strip()
TARGET_EEPROM_BYTES = int(_raw_eeprom) if _raw_eeprom.isdigit() and int(_raw_eeprom) > 0 else 0

SKIP_DIRS = {"node_modules", "dist", "build", ".git"}


def walk_files(base_dir: Path) -> list[Path]:
    if not base_dir.is_dir():
        return []
    result: list[Path] = []
    for root, dirs, files in os.walk(base_dir):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            result.append(Path(root) / name)
    return result


def patch_file(path: Path, replacer, *, required: bool = False, verify=None) -> bool:
    if not path.exists():
        if required:
            raise FileNotFoundError(f"Pflichtdatei nicht gefunden: {path}")
        print(f"[SKIP] Nicht gefunden: {path}")
        return False

    original = path.read_text(encoding="utf-8")
    updated = replacer(original)
    if updated != original:
        path.write_text(updated, encoding="utf-8")
        print(f"[OK] Gepatcht: {path.as_posix()}")
        return True

    if verify and verify(original):
        print(f"[INFO] Bereits im Zielzustand: {path.as_posix()}")
        return True

    if required:
        raise RuntimeError(f"Patch hat in Pflichtdatei nicht gegriffen: {path}")
    return False


def find_highest_macro_n(text: str) -> int:
    nums = [int(m.group(1)) for m in re.finditer(r"\bBUTTON_PRESS_MACRO_(\d+)\b", text)]
    return max(nums) if nums else 0


def expand_macro_cases(src: str, target_macros: int) -> str:
    """
    Klammer-sicherer Parser fuer `case GpioAction::BUTTON_PRESS_MACRO_N:`.
    Erkennt automatisch Fallthrough-Gruppen sowie einzelne Case-Bloecke mit Indizes.
    """
    case_re = re.compile(r"[ \t]*case\s+GpioAction::BUTTON_PRESS_MACRO_(\d+)\s*:")
    out: list[str] = []
    last_index = 0
    pos = 0
    length = len(src)

    while True:
        m = case_re.search(src, pos)
        if not m:
            break

        n = int(m.group(1))
        start = m.start()
        after_colon = m.end()

        if n < 6 or n >= target_macros:
            pos = after_colon
            continue

        if re.match(rf"\s*case\s+GpioAction::BUTTON_PRESS_MACRO_{n + 1}\b", src[after_colon:]):
            pos = after_colon
            continue

        indent_match = re.match(r"^([ \t]*)", m.group(0))
        indent = indent_match.group(1) if indent_match else ""

        before_stripped = src[:start].rstrip()
        is_fallthrough = bool(
            re.search(rf"case\s+GpioAction::BUTTON_PRESS_MACRO_{n - 1}\s*:$", before_stripped)
        )

        i = after_colon
        brace_depth = 0
        while i < length:
            ch = src[i]
            nxt = src[i + 1] if i + 1 < length else ""

            if ch == "/" and nxt == "/":
                i += 2
                while i < length and src[i] != "\n":
                    i += 1
                continue
            if ch == "/" and nxt == "*":
                i += 2
                while i < length and not (src[i] == "*" and (i + 1 < length and src[i + 1] == "/")):
                    i += 1
                i += 2
                continue
            if ch in ('"', "'"):
                quote = ch
                i += 1
                while i < length and src[i] != quote:
                    if src[i] == "\\":
                        i += 1
                    i += 1
                i += 1
                continue

            if ch == "{":
                brace_depth += 1
                i += 1
                continue
            if ch == "}":
                if brace_depth == 0:
                    break
                brace_depth -= 1
                i += 1
                continue

            if brace_depth == 0:
                rest = src[i:]
                if re.match(r"(?:case\b|default\s*:)", rest):
                    if i == 0 or not re.match(r"[A-Za-z0-9_]", src[i - 1]):
                        break
            i += 1

        raw_block = src[start:i]
        ws_match = re.search(r"(\s*)$", raw_block)
        trailing_ws = ws_match.group(1) if ws_match else "\n"
        block = raw_block[: len(raw_block) - len(trailing_ws)]
        body = block[after_colon - start :].strip()

        if is_fallthrough or not body:
            extra_cases = "\n".join(
                f"{indent}case GpioAction::BUTTON_PRESS_MACRO_{k}:"
                for k in range(n + 1, target_macros + 1)
            )
            out.append(src[last_index:after_colon])
            out.append("\n" + extra_cases)
            last_index = after_colon
            pos = after_colon
        else:
            base_idx = n - 1
            clones = [block]
            for k in range(n + 1, target_macros + 1):
                new_idx = k - 1
                cloned = block.replace(f"BUTTON_PRESS_MACRO_{n}", f"BUTTON_PRESS_MACRO_{k}")
                cloned = re.sub(rf"\[\s*{base_idx}\s*\]", f"[{new_idx}]", cloned)
                cloned = re.sub(rf"\(\s*{base_idx}\s*\)", f"({new_idx})", cloned)
                cloned = re.sub(rf"=\s*{base_idx}\s*;", f"= {new_idx};", cloned)
                cloned = re.sub(rf"(<<\s*){base_idx}\b", lambda mm, ni=new_idx: f"{mm.group(1)}{ni}", cloned)
                cloned = re.sub(
                    rf"(return\s+){base_idx}\s*;",
                    lambda mm, ni=new_idx: f"{mm.group(1)}{ni};",
                    cloned,
                )
                clones.append(cloned)

            out.append(src[last_index:start])
            out.append("\n".join(clones) + trailing_ws)
            last_index = i
            pos = i

    out.append(src[last_index:])
    return "".join(out)


def main() -> None:
    print(f"=== Patch: {TARGET_MACROS} Web-UI-Makro-Slots gestartet ===")

    # 0. Optional: FlashPROM-EEPROM erweitern, falls EEPROM_SIZE_BYTES > 32768 gesetzt ist
    if TARGET_EEPROM_BYTES > 32768:
        if TARGET_EEPROM_BYTES % 4096 != 0:
            raise ValueError(
                f"EEPROM_SIZE_BYTES ({TARGET_EEPROM_BYTES}) muss ein Vielfaches von 4096 sein!"
            )
        hex_size = f"0x{TARGET_EEPROM_BYTES:X}"
        fallback_start = f"0x{0x10200000 - TARGET_EEPROM_BYTES:08X}"

        def patch_flashprom_h(content: str) -> str:
            out = content
            if "#include <hardware/regs/addressmap.h>" not in out:
                out = out.replace(
                    "#include <hardware/flash.h>",
                    "#include <hardware/flash.h>\n#include <hardware/regs/addressmap.h>",
                    1,
                )
            out = re.sub(
                r"^#define\s+EEPROM_SIZE_BYTES\s+.*$",
                f"#define EEPROM_SIZE_BYTES    {hex_size}           // Reserve {TARGET_EEPROM_BYTES // 1024}k of flash memory (divisible by 4096 & 256)",
                out,
                flags=re.MULTILINE,
            )
            if "PICO_FLASH_SIZE_BYTES - EEPROM_SIZE_BYTES" not in out:
                addr_block = (
                    "#if defined(XIP_BASE) && defined(PICO_FLASH_SIZE_BYTES)\n"
                    "#define EEPROM_ADDRESS_START (XIP_BASE + PICO_FLASH_SIZE_BYTES - EEPROM_SIZE_BYTES)\n"
                    "#else\n"
                    f"#define EEPROM_ADDRESS_START _u({fallback_start})\n"
                    "#endif"
                )
                out = re.sub(
                    r"^#define\s+EEPROM_ADDRESS_START\s+.*$",
                    addr_block,
                    out,
                    flags=re.MULTILINE,
                )
            return out

        patch_file(
            ROOT / "lib" / "FlashPROM" / "src" / "FlashPROM.h",
            patch_flashprom_h,
            required=False,
            verify=lambda c: (
                bool(re.search(rf"#define\s+EEPROM_SIZE_BYTES\s+{hex_size}\b", c, re.IGNORECASE))
                and "PICO_FLASH_SIZE_BYTES - EEPROM_SIZE_BYTES" in c
            ),
        )

    # 1. headers/addons/input_macro.h (MAX_MACRO_LIMIT & Deklaration Mask_t macroPinMasks[...])
    def patch_input_macro_h(content: str) -> str:
        out = re.sub(
            r"#define\s+MAX_MACRO_LIMIT\s+\d+",
            f"#define MAX_MACRO_LIMIT {TARGET_MACROS}",
            content,
        )
        out = re.sub(
            r"(\bMask_t\s+macroPinMasks\s*)\[\s*\d+\s*\]",
            lambda m: f"{m.group(1)}[{TARGET_MACROS}]",
            out,
        )
        out = re.sub(
            r"(\b(?:Mask_t|uint\d+_t|int|bool|GpioAction)\s+\w*macro\w*\s*)\[\s*(?:6|8)\s*\]",
            lambda m: f"{m.group(1)}[{TARGET_MACROS}]",
            out,
            flags=re.IGNORECASE,
        )
        if TARGET_INPUTS:
            out = re.sub(
                r"#define\s+MAX_MACRO_INPUT_LIMIT\s+\d+",
                f"#define MAX_MACRO_INPUT_LIMIT {TARGET_INPUTS}",
                out,
            )
        return out

    patch_file(
        ROOT / "headers" / "addons" / "input_macro.h",
        patch_input_macro_h,
        required=True,
        verify=lambda c: (
            bool(re.search(rf"#define\s+MAX_MACRO_LIMIT\s+{TARGET_MACROS}\b", c))
            and not bool(re.search(r"\bmacroPinMasks\s*\[\s*(?:6|8)\s*\]", c))
        ),
    )

    # 2. Protobuf Nanopb max_count (proto/config.options ODER inline in proto/config.proto)
    patched_proto_limit = False
    options_file = ROOT / "proto" / "config.options"
    proto_file = ROOT / "proto" / "config.proto"

    if options_file.exists():
        def patch_options(content: str) -> str:
            out = re.sub(
                r"(MacroOptions\.macroList\s+max_count\s*:\s*)\d+",
                lambda m: f"{m.group(1)}{TARGET_MACROS}",
                content,
            )
            if TARGET_INPUTS:
                out = re.sub(
                    r"(Macro\.macroInputs\s+max_count\s*:\s*)\d+",
                    lambda m: f"{m.group(1)}{TARGET_INPUTS}",
                    out,
                )
            return out

        patched_proto_limit = patch_file(
            options_file,
            patch_options,
            required=False,
            verify=lambda c: bool(re.search(rf"MacroOptions\.macroList\s+max_count\s*:\s*{TARGET_MACROS}\b", c)),
        )

    if not patched_proto_limit and proto_file.exists():
        def patch_proto(content: str) -> str:
            out = re.sub(
                r"(macroList\s*=\s*\d+\s*\[[^\]]*max_count\s*=\s*)\d+",
                lambda m: f"{m.group(1)}{TARGET_MACROS}",
                content,
            )
            if TARGET_INPUTS:
                out = re.sub(
                    r"(macroInputs\s*=\s*\d+\s*\[[^\]]*max_count\s*=\s*)\d+",
                    lambda m: f"{m.group(1)}{TARGET_INPUTS}",
                    out,
                )
            return out

        patched_proto_limit = patch_file(
            proto_file,
            patch_proto,
            required=False,
            verify=lambda c: bool(
                re.search(rf"macroList\s*=\s*\d+\s*\[[^\]]*max_count\s*=\s*{TARGET_MACROS}\b", c)
            ),
        )

    if not patched_proto_limit:
        raise RuntimeError(
            "Konnte macroList max_count weder in proto/config.options noch in proto/config.proto patchen!"
        )

    # 3. proto/enums.proto -> enum GpioAction bis BUTTON_PRESS_MACRO_10 erweitern
    macro_ids: dict[int, int] = {}

    def patch_enums(content: str) -> str:
        enum_match = re.search(r"enum\s+GpioAction\s*\{([\s\S]*?)\}", content)
        if not enum_match:
            raise RuntimeError("enum GpioAction in proto/enums.proto nicht gefunden!")

        enum_block = enum_match.group(0)
        enum_body = enum_match.group(1)

        for mm in re.finditer(r"\bBUTTON_PRESS_MACRO_(\d+)\s*=\s*(\d+)", enum_body):
            macro_ids[int(mm.group(1))] = int(mm.group(2))

        all_ids = [int(mm.group(1)) for mm in re.finditer(r"=\s*(\d+)\s*(?:\[[^\]]*\]\s*)?;", enum_body)]
        max_id = max(all_ids)

        additions: list[str] = []
        for n in range(7, TARGET_MACROS + 1):
            if n not in macro_ids:
                max_id += 1
                macro_ids[n] = max_id
                additions.append(f"    BUTTON_PRESS_MACRO_{n} = {max_id};")

        if not additions:
            return content

        print(
            f"[INFO] Neue GpioAction IDs -> "
            f"MACRO_7..MACRO_{TARGET_MACROS} ({macro_ids[7]}..{macro_ids[TARGET_MACROS]})"
        )
        updated_block = re.sub(r"\}\s*$", "\n".join(additions) + "\n}", enum_block)
        return content.replace(enum_block, updated_block, 1)

    patch_file(
        ROOT / "proto" / "enums.proto",
        patch_enums,
        required=True,
        verify=lambda c: f"BUTTON_PRESS_MACRO_{TARGET_MACROS}" in c,
    )

    # 4. src/addons/input_macro.cpp erweitern (nur Array-Deklarationen + switch-Cases, Indizes bleiben erhalten)
    def patch_input_macro_cpp(content: str) -> str:
        out = re.sub(
            r"(\bGpioAction\s+\w+\s*)\[\s*(?:6|8)\s*\]",
            lambda m: f"{m.group(1)}[{TARGET_MACROS}]",
            content,
        )
        out = expand_macro_cases(out, TARGET_MACROS)

        if f"BUTTON_PRESS_MACRO_{TARGET_MACROS}" not in out:
            base_n = find_highest_macro_n(out)
            if 6 <= base_n < TARGET_MACROS:
                if re.search(rf"<=\s*GpioAction::BUTTON_PRESS_MACRO_{base_n}\b", out):
                    out = re.sub(
                        rf"(<=\s*GpioAction::BUTTON_PRESS_MACRO_){base_n}\b",
                        lambda m: f"{m.group(1)}{TARGET_MACROS}",
                        out,
                    )
                else:
                    extra = ",\n        ".join(
                        f"GpioAction::BUTTON_PRESS_MACRO_{k}" for k in range(base_n + 1, TARGET_MACROS + 1)
                    )
                    out = re.sub(
                        rf"(GpioAction::BUTTON_PRESS_MACRO_{base_n})\b",
                        lambda m: f"{m.group(1)},\n        {extra}",
                        out,
                    )
        return out

    patch_file(
        ROOT / "src" / "addons" / "input_macro.cpp",
        patch_input_macro_cpp,
        required=True,
        verify=lambda c: f"BUTTON_PRESS_MACRO_{TARGET_MACROS}" in c,
    )

    # 5. Weitere C++-Dateien in src/ und headers/ (z. B. config_utils, ButtonLayoutScreen, PinViewerScreen)
    for file_path in walk_files(ROOT / "src") + walk_files(ROOT / "headers"):
        if file_path.name in ("input_macro.cpp", "input_macro.h"):
            continue
        if file_path.suffix not in (".cpp", ".c", ".h", ".hpp"):
            continue
        text = file_path.read_text(encoding="utf-8", errors="ignore")
        if "BUTTON_PRESS_MACRO_" not in text:
            continue

        base_n = find_highest_macro_n(text)
        if base_n < 6 or base_n >= TARGET_MACROS:
            continue

        def patch_other_cpp(content: str, bn: int = base_n) -> str:
            out = re.sub(
                r"(\bGpioAction\s+\w+\s*)\[\s*(?:6|8)\s*\]",
                lambda m: f"{m.group(1)}[{TARGET_MACROS}]",
                content,
            )

            def repl_case(m: re.Match) -> str:
                indent = re.match(r"^([ \t]*)", m.group(1)).group(1)
                extras = "\n".join(
                    f"{indent}case GpioAction::BUTTON_PRESS_MACRO_{k}:"
                    for k in range(bn + 1, TARGET_MACROS + 1)
                )
                return f"{m.group(1)}\n{extras}"

            out = re.sub(
                rf"([ \t]*case\s+GpioAction::BUTTON_PRESS_MACRO_{bn}\s*:)",
                repl_case,
                out,
            )

            def repl_pair(m: re.Match) -> str:
                entry, second_arg, comma = m.group(1), m.group(2), m.group(3)
                entries = [entry]
                for k in range(bn + 1, TARGET_MACROS + 1):
                    new_second = re.sub(rf"{bn}(?!\d)", str(k), second_arg)
                    e = entry.replace(f"BUTTON_PRESS_MACRO_{bn}", f"BUTTON_PRESS_MACRO_{k}")
                    e = e.replace(second_arg, new_second, 1)
                    entries.append(e)
                return ",\n".join(entries) + comma

            out = re.sub(
                rf"([ \t]*\{{\s*GpioAction::BUTTON_PRESS_MACRO_{bn}\s*,\s*([^}}\n]*?)\s*\}})(,?)",
                repl_pair,
                out,
            )

            out = re.sub(
                rf"(<=\s*GpioAction::BUTTON_PRESS_MACRO_){bn}\b",
                lambda m: f"{m.group(1)}{TARGET_MACROS}",
                out,
            )

            if f"BUTTON_PRESS_MACRO_{TARGET_MACROS}" not in out:
                def repl_bare(m: re.Match) -> str:
                    indent, ref, comma = m.group(1), m.group(2), m.group(3)
                    lines = [f"{indent}{ref}"] + [
                        f"{indent}GpioAction::BUTTON_PRESS_MACRO_{k}"
                        for k in range(bn + 1, TARGET_MACROS + 1)
                    ]
                    return ",\n".join(lines) + comma

                out = re.sub(
                    rf"([ \t]*)(GpioAction::BUTTON_PRESS_MACRO_{bn})(,?)",
                    repl_bare,
                    out,
                )

            return out

        patch_file(file_path, patch_other_cpp)

    # 6. Web-UI (www/src): Limits, Locales & GpioAction-Mappings
    patched_limit_files = 0
    patched_action_files = 0

    for file_path in walk_files(ROOT / "www" / "src"):
        if file_path.suffix not in (".ts", ".tsx", ".js", ".jsx", ".json"):
            continue

        original = file_path.read_text(encoding="utf-8", errors="ignore")
        updated = original

        is_macro_file = bool(
            re.search(r"macro", str(file_path), re.IGNORECASE)
            or re.search(r"MAX_MACRO_|MACRO_LIMIT|macroList|macroInputs", updated)
        )

        if is_macro_file:
            before = updated
            updated = re.sub(
                r"((?:MAX_MACRO_LIMIT|MAX_MACROS|MACRO_LIMIT)\s*=\s*)\d+",
                lambda m: f"{m.group(1)}{TARGET_MACROS}",
                updated,
            )
            updated = re.sub(
                r"(macroList\.length\s*(?:<|>=|===?)\s*)(?:6|8)\b",
                lambda m: f"{m.group(1)}{TARGET_MACROS}",
                updated,
            )
            if TARGET_INPUTS:
                updated = re.sub(
                    r"((?:MAX_MACRO_INPUT_LIMIT|MAX_MACRO_INPUTS|MACRO_INPUT_LIMIT|MACRO_INPUTS_MAX)\s*=\s*)\d+",
                    lambda m: f"{m.group(1)}{TARGET_INPUTS}",
                    updated,
                )
                updated = re.sub(
                    r"(macroInputs\.length\s*(?:<|>=|===?)\s*)(?:30|20)\b",
                    lambda m: f"{m.group(1)}{TARGET_INPUTS}",
                    updated,
                )
            if updated != before:
                patched_limit_files += 1

        if "BUTTON_PRESS_MACRO_" in updated:
            bn = find_highest_macro_n(updated)
            if 6 <= bn < TARGET_MACROS:
                before = updated

                if re.search(rf"\bBUTTON_PRESS_MACRO_{bn}\s*=\s*\d+", updated):
                    def repl_ts_enum(m: re.Match) -> str:
                        indent, val, comma = m.group(1), m.group(2), m.group(3)
                        lines = [f"{indent}BUTTON_PRESS_MACRO_{bn}{val}"] + [
                            f"{indent}BUTTON_PRESS_MACRO_{k} = {macro_ids[k]}"
                            for k in range(bn + 1, TARGET_MACROS + 1)
                        ]
                        return ",\n".join(lines) + comma

                    updated = re.sub(
                        rf"([ \t]*)BUTTON_PRESS_MACRO_{bn}(\s*=\s*\d+)(,?)",
                        repl_ts_enum,
                        updated,
                    )

                if updated == before and re.search(rf"BUTTON_PRESS_MACRO_{bn}['\"]?\s*:\s*\d+", updated):
                    def repl_num_obj(m: re.Match) -> str:
                        indent, q, val, comma = m.group(1), m.group(2), m.group(3), m.group(4)
                        lines = [f"{indent}{q}BUTTON_PRESS_MACRO_{bn}{q}{val}"] + [
                            f"{indent}{q}BUTTON_PRESS_MACRO_{k}{q}: {macro_ids[k]}"
                            for k in range(bn + 1, TARGET_MACROS + 1)
                        ]
                        return ",\n".join(lines) + comma

                    updated = re.sub(
                        rf"([ \t]*)(['\"]?)BUTTON_PRESS_MACRO_{bn}\2(\s*:\s*\d+)(,?)",
                        repl_num_obj,
                        updated,
                    )

                if re.search(rf"BUTTON_PRESS_MACRO_{bn}['\"]?\s*:\s*['\"][^'\"]+['\"]", updated):
                    def repl_str_obj(m: re.Match) -> str:
                        indent, kq, colon, vq, prefix, suffix, comma = m.groups()
                        lines = [f"{indent}{kq}BUTTON_PRESS_MACRO_{bn}{kq}{colon}{vq}{prefix}{bn}{suffix}{vq}"] + [
                            f"{indent}{kq}BUTTON_PRESS_MACRO_{k}{kq}{colon}{vq}{prefix}{k}{suffix}{vq}"
                            for k in range(bn + 1, TARGET_MACROS + 1)
                        ]
                        return ",\n".join(lines) + comma

                    updated = re.sub(
                        rf"([ \t]*)(['\"]?)BUTTON_PRESS_MACRO_{bn}\2(\s*:\s*)(['\"])([^'\"]*?){bn}([^'\"]*?)\4(,?)",
                        repl_str_obj,
                        updated,
                    )

                if updated == before and re.search(rf"BUTTON_PRESS_MACRO_{bn}(?![\w'\":=])", updated):
                    def repl_web_bare(m: re.Match) -> str:
                        indent, ref, comma = m.group(1), m.group(2), m.group(3)
                        lines = [f"{indent}{ref}"] + [
                            f"{indent}{ref.replace(f'MACRO_{bn}', f'MACRO_{k}')}"
                            for k in range(bn + 1, TARGET_MACROS + 1)
                        ]
                        return ",\n".join(lines) + comma

                    updated = re.sub(
                        rf"([ \t]*)([\w.]*BUTTON_PRESS_MACRO_{bn})(,?)",
                        repl_web_bare,
                        updated,
                    )

                if updated != before:
                    patched_action_files += 1

        if updated != original:
            file_path.write_text(updated, encoding="utf-8")
            print(f"[OK] Web-UI gepatcht: {file_path.as_posix()}")

    print(
        f"[FERTIG] {TARGET_MACROS}-Makro-Patch abgeschlossen "
        f"(IDs {macro_ids.get(7)}..{macro_ids.get(TARGET_MACROS)}, "
        f"{patched_limit_files} Limit-Dateien, {patched_action_files} GpioAction-Dateien)."
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"::error::patch_10_macros.py fehlgeschlagen: {exc}", file=sys.stderr)
        sys.exit(1)
