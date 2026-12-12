#!/usr/bin/env python3
"""
Patch 05: Echtes EEPROM-Sparen (Config_size Reduktion) für GP2040-CE.
Steuerung über Umgebungsvariablen aus dem Workflow.
"""

import os
import re
from pathlib import Path

ROOT = Path(".")
PROTO_FILE = ROOT / "proto" / "config.proto"
OPTIONS_FILE = ROOT / "proto" / "config.options"
CMAKE_FILE = ROOT / "CMakeLists.txt"
GP2040_CPP = ROOT / "src" / "gp2040.cpp"
GP2040AUX_CPP = ROOT / "src" / "gp2040aux.cpp"
CONFIG_UTILS_CPP = ROOT / "src" / "config_utils.cpp"
WEBCONFIG_CPP = ROOT / "src" / "webconfig.cpp"


def env_enabled(name: str, default: bool = False) -> bool:
    val = os.environ.get(name, str(default)).strip().lower()
    return val in ("1", "true", "yes", "on")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. Build-sicheres Protobuf-Shrinking (proto/config.proto + config.options)
# ---------------------------------------------------------------------------
def shrink_proto_field(message: str, field: str, option_key: str, new_val: int) -> bool:
    """
    Verkleinert max_count oder max_size sowohl in proto/config.options
    als auch (falls inline definiert) in proto/config.proto.
    """
    changed = False

    if PROTO_FILE.exists():
        proto = read_text(PROTO_FILE)
        msg_pattern = re.compile(
            rf"(message\s+{re.escape(message)}\s*\{{.*?\n\}})",
            re.DOTALL,
        )

        def replace_in_msg(match: re.Match) -> str:
            nonlocal changed
            block = match.group(1)
            field_pattern = re.compile(
                rf"([^\n]*\b{re.escape(field)}\b[^\n]*\(nanopb\)\.{re.escape(option_key)}\s*=\s*)(\d+)"
            )
            new_block, count = field_pattern.subn(rf"\g<1>{new_val}", block)
            if count > 0:
                changed = True
            return new_block

        updated_proto = msg_pattern.sub(replace_in_msg, proto)
        if updated_proto != proto:
            write_text(PROTO_FILE, updated_proto)

    if OPTIONS_FILE.exists():
        opts = read_text(OPTIONS_FILE)
        opt_pattern = re.compile(
            rf"^({re.escape(message)}\.{re.escape(field)}\s+[^\n]*\b{re.escape(option_key)}\s*:\s*)(\d+)",
            re.MULTILINE,
        )
        new_opts, count = opt_pattern.subn(rf"\g<1>{new_val}", opts)
        if count > 0:
            write_text(OPTIONS_FILE, new_opts)
            changed = True
        elif not changed:
            addition = f"\n# Patch 05 EEPROM-Shrink\n{message}.{field} {option_key}:{new_val}\n"
            write_text(OPTIONS_FILE, opts.rstrip() + "\n" + addition)
            changed = True

    return changed


def clamp_cpp_loops(rel_paths: list[str], replacements: list[tuple[str, str]]) -> None:
    """Schützt hartcodierte Schleifengrenzen und Indizes vor Out-of-Bounds nach dem Shrinken."""
    for rel in rel_paths:
        p = ROOT / rel
        if not p.exists():
            continue
        text = read_text(p)
        updated = text
        for pattern, repl in replacements:
            updated = re.sub(pattern, repl, updated, flags=re.MULTILINE)
        if updated != text:
            write_text(p, updated)
            print(f"  [Clamp] Loop-/Größen-Guard in {rel} angepasst.")


# ---------------------------------------------------------------------------
# 2. Vollständiges Add-on-Stripping (Proto + CMake + C++ Referenzen)
# ---------------------------------------------------------------------------
def comment_out_proto_addon_field(field_name: str) -> bool:
    if not PROTO_FILE.exists():
        return False
    proto = read_text(PROTO_FILE)
    pattern = re.compile(
        rf"^(\s*optional\s+\w+\s+{re.escape(field_name)}\s*=\s*\d+\s*;)",
        re.MULTILINE,
    )
    updated, count = pattern.subn(r"// [Patch 05 stripped] \1", proto)
    if count > 0:
        write_text(PROTO_FILE, updated)
        return True
    return False


def remove_from_cmake(cpp_rel_path: str) -> bool:
    if not CMAKE_FILE.exists():
        return False
    cmake = read_text(CMAKE_FILE)
    pattern = re.compile(rf'^([ \t]*"?{re.escape(cpp_rel_path)}"?[ \t]*)$', re.MULTILINE)
    updated, count = pattern.subn(r"# [Patch 05 stripped] \1", cmake)
    if count > 0:
        write_text(CMAKE_FILE, updated)
        return True
    return False


def remove_from_gp2040_cpp(header_name: str, class_name: str) -> bool:
    """Entfernt #include und addons.LoadAddon(...) / LoadUSBAddon(...) in gp2040.cpp (Core 0) & gp2040aux.cpp (Core 1)."""
    changed_any = False
    for target in (GP2040_CPP, GP2040AUX_CPP):
        if not target.exists():
            continue
        text = read_text(target)
        updated = re.sub(
            rf'^(\s*#include\s+"addons/{re.escape(header_name)}".*)$',
            r"// [Patch 05 stripped] \1",
            text,
            flags=re.MULTILINE,
        )
        updated = re.sub(
            rf"^(\s*addons\.Load(?:USB)?Addon\s*\(\s*new\s+{re.escape(class_name)}\s*\([^)]*\)[^\n;]*;.*)$",
            r"// [Patch 05 stripped] \1",
            updated,
            flags=re.MULTILINE,
        )
        if updated != text:
            write_text(target, updated)
            changed_any = True
    return changed_any


def find_matching_brace(text: str, open_idx: int) -> int:
    """Findet die schließende geschweifte Klammer unter Berücksichtigung von Strings/Kommentaren."""
    depth = 0
    i = open_idx
    n = len(text)
    in_str = None
    in_line_comment = False
    in_block_comment = False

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
        elif in_str:
            if ch == "\\":
                i += 1
            elif ch == in_str:
                in_str = None
        else:
            if ch == "/" and nxt == "/":
                in_line_comment = True
                i += 1
            elif ch == "/" and nxt == "*":
                in_block_comment = True
                i += 1
            elif ch in ('"', "'"):
                in_str = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    return -1


def sanitize_migration_expressions(text: str, proto_field: str) -> str:
    """
    Ersetzt in gpioMappingsMigrationCore() Inline-Zugriffe auf gestrippte Optionen
    sicher durch false / -1, damit keine offenen Klammern oder kaputten Ternaries entstehen.
    """
    m = re.search(r"void\s+gpioMappingsMigrationCore\s*\([^)]*\)\s*\{", text)
    if not m:
        return text
    brace_open = text.find("{", m.start())
    brace_close = find_matching_brace(text, brace_open)
    if brace_close == -1:
        return text

    fn_body = text[brace_open : brace_close + 1]
    pf = re.escape(proto_field)

    fn_body = re.sub(
        rf"(?:[\w]+(?:\.|->))*{pf}\.enabled\b(?!\s*=[^=])",
        "false",
        fn_body,
    )
    fn_body = re.sub(
        rf"(?:[\w]+(?:\.|->))*{pf}\.deprecated\w+\b(?!\s*=[^=])",
        "-1",
        fn_body,
    )

    return text[:brace_open] + fn_body + text[brace_close + 1 :]


def strip_cpp_addon_references(
    path: Path, proto_field: str, tokens: list[str], helper_types: list[str]
) -> bool:
    """
    Entfernt gezielt Funktionsdefinitionen, Kontrollblöcke und Statements,
    die gestrippte AddonOptions-Member oder lokale Aliase davon nutzen.
    """
    if not path.exists():
        return False

    original = read_text(path)
    text = original

    if path.name == "config_utils.cpp":
        text = sanitize_migration_expressions(text, proto_field)

    for htype in helper_types:
        fn_re = re.compile(
            rf"(?:^|\n)[^\n;{{}}]*\b{re.escape(htype)}\b[^\n;{{}}]*\([^;{{}}]*\)\s*\{{",
            re.MULTILINE,
        )
        while True:
            m = fn_re.search(text)
            if not m:
                break
            brace_open = text.find("{", m.start())
            brace_close = find_matching_brace(text, brace_open)
            if brace_close == -1:
                break
            text = text[: m.start()] + "\n// [Patch 05 stripped helper]\n" + text[brace_close + 1 :]

    local_vars: set[str] = set()
    if helper_types:
        type_alt = "|".join(re.escape(t) for t in helper_types)
        alias_re = re.compile(rf"\b(?:{type_alt})\s*[&*]*\s*(\w+)\s*=")
        for m in alias_re.finditer(text):
            local_vars.add(m.group(1))

    ref_parts = [rf"\b(?:{'|'.join(re.escape(t) for t in tokens)})\b"]
    if local_vars:
        var_alt = "|".join(re.escape(v) for v in sorted(local_vars))
        ref_parts.append(rf"\b(?:{var_alt})\s*(?:\.|->)")
    ref_pattern = "|".join(ref_parts)

    block_re = re.compile(
        rf"\b(if|for|while)\s*\([^\n{{}}]*(?:{ref_pattern})[^\n{{}}]*\)\s*\{{",
        re.MULTILINE,
    )
    pos = 0
    while True:
        m = block_re.search(text, pos)
        if not m:
            break
        line_start = text.rfind("\n", 0, m.start()) + 1
        if "//" in text[line_start : m.start()]:
            pos = m.end()
            continue
        brace_open = text.find("{", m.start())
        brace_close = find_matching_brace(text, brace_open)
        if brace_close == -1:
            pos = m.end()
            continue
        kw = m.group(1)
        replacement = (
            "if (false) { /* [Patch 05 stripped] */ }"
            if kw == "if"
            else "/* [Patch 05 stripped loop] */"
        )
        text = text[: m.start()] + replacement + text[brace_close + 1 :]
        pos = m.start() + len(replacement)

    lines = text.splitlines(keepends=True)
    new_lines = []
    line_ref_re = re.compile(ref_pattern)
    skip_until_semicolon = False

    for line in lines:
        stripped = line.lstrip()
        if skip_until_semicolon:
            new_lines.append(f"// [Patch 05] {line}")
            if ";" in line:
                skip_until_semicolon = False
            continue

        if not stripped.startswith("//") and line_ref_re.search(line):
            new_lines.append(f"// [Patch 05] {line}")
            if ";" not in line and "{" not in line and "}" not in line:
                skip_until_semicolon = True
        else:
            new_lines.append(line)

    result = "".join(new_lines)
    if result != original:
        write_text(path, result)
        return True
    return False


def find_referencing_cpp_files(proto_field: str, exclude_rels: list[str]) -> list[Path]:
    """Findet alle .cpp-Dateien in src/, die das entfernte Proto-Feld referenzieren."""
    exclude_paths = {(ROOT / rel).resolve() for rel in exclude_rels}
    targets: list[Path] = []
    seen: set[Path] = set()

    for default_p in (CONFIG_UTILS_CPP, WEBCONFIG_CPP):
        if default_p.exists():
            resolved = default_p.resolve()
            if resolved not in exclude_paths:
                targets.append(default_p)
                seen.add(resolved)

    src_dir = ROOT / "src"
    if src_dir.is_dir():
        for p in sorted(src_dir.rglob("*.cpp")):
            resolved = p.resolve()
            if resolved in exclude_paths or resolved in seen:
                continue
            if proto_field in read_text(p):
                targets.append(p)
                seen.add(resolved)

    return targets


def full_strip_addon(cfg: dict) -> None:
    name = cfg["label"]
    cmake_srcs = cfg.get("cmake_srcs") or [cfg["cmake_src"]]
    p_ok = comment_out_proto_addon_field(cfg["proto_field"])
    c_results = {src: remove_from_cmake(src) for src in cmake_srcs}
    g_ok = remove_from_gp2040_cpp(cfg["header"], cfg["class"])

    patched_files = []
    for cpp_file in find_referencing_cpp_files(cfg["proto_field"], cmake_srcs):
        if strip_cpp_addon_references(cpp_file, cfg["proto_field"], cfg["tokens"], cfg["types"]):
            patched_files.append(str(cpp_file.as_posix()))

    print(
        f"[Full-Strip] {name}: proto={p_ok}, cmake={c_results}, gp2040={g_ok}, "
        f"cpp_refs={patched_files}"
    )


# ---------------------------------------------------------------------------
# Hauptprogramm
# ---------------------------------------------------------------------------
def main() -> None:
    print("=== Patch 05: EEPROM-Pruning gestartet ===")
    any_action = False

    # --- A) Build-sicheres Protobuf-Shrinking ---
    if env_enabled("PRUNE_SPLASH_IMAGE"):
        ok = shrink_proto_field("DisplayOptions", "splashImage", "max_size", 16)
        clamp_cpp_loops(
            ["src/config_utils.cpp", "src/webconfig.cpp", "src/addons/display.cpp"],
            [
                (r"sizeof\s*\(\s*splashImage\s*\)", "sizeof(DisplayOptions::splashImage.bytes)"),
                (r"\b1024\b(?=\s*\)\s*;?\s*//.*splash)", "sizeof(DisplayOptions::splashImage.bytes)"),
            ],
        )
        print(f"[Shrink] DisplayOptions.splashImage -> max_size:16 (changed={ok})")
        any_action = True

    if env_enabled("PRUNE_EXTRA_PROFILES"):
        ok = shrink_proto_field("ProfileOptions", "gpioMappingsSets", "max_count", 1)
        clamp_cpp_loops(
            ["src/config_utils.cpp", "src/webconfig.cpp", "src/storagemanager.cpp"],
            [
                (
                    r"for\s*\(\s*(int|uint8_t|uint16_t|size_t)\s+(\w+)\s*=\s*0\s*;\s*\2\s*<\s*3\s*;\s*\2\+\+\s*\)(?=[^{]*gpioMappingsSets)",
                    r"for (\1 \2 = 0; \2 < (\1)(sizeof(ProfileOptions::gpioMappingsSets)/sizeof(ProfileOptions::gpioMappingsSets[0])); \2++)",
                ),
                (
                    r"for\s*\(\s*(int|uint8_t|uint16_t|size_t)\s+(\w+)\s*=\s*0\s*;\s*\2\s*<=\s*MAX_PROFILES\s*-\s*2\s*;",
                    r"for (\1 \2 = 0; \2 < (\1)(sizeof(ProfileOptions::gpioMappingsSets)/sizeof(ProfileOptions::gpioMappingsSets[0]));",
                ),
                (
                    r"^([ \t]*[^\n/]*\bgpioMappingsSets\[[1-9]\d*\][^\n]*;\s*)$",
                    r"// [Patch 05 bounds] \1",
                ),
            ],
        )
        print(f"[Shrink] ProfileOptions.gpioMappingsSets -> max_count:1 (changed={ok})")
        any_action = True

    if env_enabled("PRUNE_HE_TRIGGER"):
        ok = shrink_proto_field("HETriggerOptions", "triggers", "max_count", 1)
        clamp_cpp_loops(
            ["src/config_utils.cpp", "src/webconfig.cpp", "src/addons/he_trigger.cpp"],
            [
                (
                    r"heTriggerOptions\.triggers_count\s*=\s*(?:32|HETRIGGER_COUNT)\s*;",
                    "heTriggerOptions.triggers_count = 1;",
                ),
                (
                    r"for\s*\(\s*(int|uint8_t|uint16_t|size_t)\s+(\w+)\s*=\s*0\s*;\s*\2\s*<\s*(?:32|HETRIGGER_COUNT)\s*;",
                    r"for (\1 \2 = 0; \2 < (\1)(sizeof(HETriggerOptions::triggers)/sizeof(HETriggerOptions::triggers[0]));",
                ),
                (
                    r"^([ \t]*INIT_UNSET_PROPERTY\s*\([^\n]*heTriggerOptions\.triggers\[[1-9]\d*\][^\n]*)$",
                    r"// [Patch 05 bounds] \1",
                ),
            ],
        )
        print(f"[Shrink] HETriggerOptions.triggers -> max_count:1 (changed={ok})")
        any_action = True

    if env_enabled("PRUNE_PCF8575"):
        ok = shrink_proto_field("PCF8575Options", "pins", "max_count", 1)
        clamp_cpp_loops(
            [
                "src/config_utils.cpp",
                "src/webconfig.cpp",
                "src/addons/pcf8575.cpp",
                "src/addons/i2c_gpio_pcf8575.cpp",
            ],
            [
                (
                    r"pcf8575Options\.pins_count\s*=\s*(?:16|PCF8575_PIN_COUNT)\s*;",
                    "pcf8575Options.pins_count = 1;",
                ),
                (
                    r"for\s*\(\s*(int|uint8_t|uint16_t|size_t)\s+(\w+)\s*=\s*0\s*;\s*\2\s*<\s*(?:16|PCF8575_PIN_COUNT)\s*;",
                    r"for (\1 \2 = 0; \2 < (\1)(sizeof(PCF8575Options::pins)/sizeof(PCF8575Options::pins[0]));",
                ),
            ],
        )
        print(f"[Shrink] PCF8575Options.pins -> max_count:1 (changed={ok})")
        any_action = True

    if env_enabled("PRUNE_REACTIVE_LED"):
        ok = shrink_proto_field("ReactiveLEDOptions", "leds", "max_count", 1)
        clamp_cpp_loops(
            ["src/config_utils.cpp", "src/webconfig.cpp", "src/addons/reactiveleds.cpp"],
            [
                (
                    r"reactiveLEDOptions\.leds_count\s*=\s*(?:10|REACTIVE_LED_COUNT)\s*;",
                    "reactiveLEDOptions.leds_count = 1;",
                ),
                (
                    r"for\s*\(\s*(int|uint8_t|uint16_t|size_t)\s+(\w+)\s*=\s*0\s*;\s*\2\s*<\s*(?:10|REACTIVE_LED_COUNT)\s*;",
                    r"for (\1 \2 = 0; \2 < (\1)(sizeof(ReactiveLEDOptions::leds)/sizeof(ReactiveLEDOptions::leds[0]));",
                ),
            ],
        )
        print(f"[Shrink] ReactiveLEDOptions.leds -> max_count:1 (changed={ok})")
        any_action = True

    # --- B) Vollständiges Add-on-Stripping ---
    strip_targets = [
        (
            "PRUNE_WII",
            {
                "label": "Wii Extensions",
                "proto_field": "wiiOptions",
                "cmake_srcs": ["src/addons/wiiext.cpp"],
                "header": "wiiext.h",
                "class": "WiiExtensionInput",
                "tokens": ["wiiOptions", "has_wiiOptions", "WiiExtension"],
                "types": ["WiiOptions"],
            },
        ),
        (
            "PRUNE_KEYBOARD_HOST",
            {
                "label": "Keyboard Host",
                "proto_field": "keyboardHostOptions",
                "cmake_srcs": [
                    "src/addons/keyboard_host.cpp",
                    "src/addons/keyboard_host_listener.cpp",
                ],
                "header": "keyboard_host.h",
                "class": "KeyboardHostAddon",
                "tokens": ["keyboardHostOptions", "has_keyboardHostOptions"],
                "types": ["KeyboardHostOptions"],
            },
        ),
        (
            "PRUNE_SNES",
            {
                "label": "SNES Extension",
                "proto_field": "snesOptions",
                "cmake_srcs": ["src/addons/snes_input.cpp"],
                "header": "snes_input.h",
                "class": "SNESpadInput",
                "tokens": ["snesOptions", "has_snesOptions"],
                "types": ["SNESOptions"],
            },
        ),
        (
            "PRUNE_ROTARY",
            {
                "label": "Rotary Encoder",
                "proto_field": "rotaryOptions",
                "cmake_srcs": ["src/addons/rotaryencoder.cpp"],
                "header": "rotaryencoder.h",
                "class": "RotaryEncoderInput",
                "tokens": ["rotaryOptions", "has_rotaryOptions"],
                "types": ["RotaryOptions"],
            },
        ),
        (
            "PRUNE_BUZZER",
            {
                "label": "Buzzer Speaker",
                "proto_field": "buzzerOptions",
                "cmake_srcs": ["src/addons/buzzerspeaker.cpp"],
                "header": "buzzerspeaker.h",
                "class": "BuzzerSpeakerAddon",
                "tokens": ["buzzerOptions", "has_buzzerOptions"],
                "types": ["BuzzerOptions"],
            },
        ),
    ]

    for env_key, cfg in strip_targets:
        if env_enabled(env_key):
            full_strip_addon(cfg)
            any_action = True

    if not any_action:
        print("Keine Patch-05-Optionen aktiviert – Quellen bleiben unverändert.")
    else:
        print("=== Patch 05 erfolgreich angewendet ===")


if __name__ == "__main__":
    main()
