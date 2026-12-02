import os
import re
import sys

suppress_select = (
    "true" if os.environ.get("SUPPRESS_SELECT_OUTPUT", "true").lower() == "true" else "false"
)

script_dir = os.path.dirname(os.path.abspath(__file__))
template_header = os.path.join(script_dir, "03_hardcoded_macros.h")
target_header = os.path.join("headers", "addons", "hardcoded_macros.h")

if not os.path.isfile(template_header):
    print(f"[FEHLER] Vorlage nicht gefunden: {template_header}", file=sys.stderr)
    sys.exit(1)

with open(template_header, "r", encoding="utf-8") as f:
    header_code = f.read()

header_code, count = re.subn(
    r"(constexpr\s+bool\s+SUPPRESS_SELECT_OUTPUT\s*=\s*)(?:true|false);",
    rf"\g<1>{suppress_select};",
    header_code,
    count=1,
)
if count != 1:
    print("[FEHLER] Konnte SUPPRESS_SELECT_OUTPUT in 03_hardcoded_macros.h nicht setzen!", file=sys.stderr)
    sys.exit(1)

os.makedirs(os.path.dirname(target_header), exist_ok=True)
with open(target_header, "w", encoding="utf-8", newline="\n") as f:
    f.write(header_code)
print(f"[OK] Geschrieben: {target_header} (SUPPRESS_SELECT_OUTPUT={suppress_select})")

# src/gp2040.cpp patchen
gp2040_cpp = os.path.join("src", "gp2040.cpp")
if not os.path.isfile(gp2040_cpp):
    print(f"[FEHLER] {gp2040_cpp} nicht gefunden!", file=sys.stderr)
    sys.exit(1)

with open(gp2040_cpp, "r", encoding="utf-8") as f:
    src = f.read()

include_line = '#include "addons/hardcoded_macros.h"'
if include_line not in src:
    m_inc = re.search(r'(#include\s+"gp2040\.h"\s*\n)', src)
    if m_inc:
        src = src[: m_inc.end()] + include_line + "\n" + src[m_inc.end() :]
    else:
        src = include_line + "\n" + src
    print("[OK] #include in src/gp2040.cpp eingefuegt.")
else:
    print("[INFO] #include in src/gp2040.cpp bereits vorhanden.")

if "HardcodedMacros::process(" not in src:
    m_hk = re.search(r"^([ \t]*)(\w+)->hotkey\(\);", src, flags=re.MULTILINE)
    if m_hk:
        indent, var_name = m_hk.group(1), m_hk.group(2)
        inject = f"\n{indent}HardcodedMacros::process({var_name});"
        src = src[: m_hk.end()] + inject + src[m_hk.end() :]
        print(f"[OK] HardcodedMacros::process({var_name}) nach hotkey() eingefuegt.")
    else:
        m_proc = re.search(r"^([ \t]*)(\w+)->process\(\);", src, flags=re.MULTILINE)
        if not m_proc:
            print("[FEHLER] Konnte weder hotkey() noch process() in src/gp2040.cpp finden!", file=sys.stderr)
            sys.exit(1)
        indent, var_name = m_proc.group(1), m_proc.group(2)
        inject = f"{indent}HardcodedMacros::process({var_name});\n"
        src = src[: m_proc.start()] + inject + src[m_proc.start() :]
        print(f"[OK] HardcodedMacros::process({var_name}) vor process() eingefuegt.")
else:
    print("[INFO] HardcodedMacros::process(...) bereits vorhanden.")

with open(gp2040_cpp, "w", encoding="utf-8", newline="\n") as f:
    f.write(src)

print("[FERTIG] Patch 03 (Hardcoded Banks) abgeschlossen.")
