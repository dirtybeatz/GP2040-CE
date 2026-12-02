import os
import re
import sys

required_header = os.path.join("headers", "addons", "hardcoded_macros.h")
if not os.path.isfile(required_header):
    print(
        f"[FEHLER] {required_header} fehlt! Patch 04 benoetigt Patch 03 (Hardcoded Banks).",
        file=sys.stderr,
    )
    sys.exit(1)

bls_path = os.path.join("src", "display", "ui", "screens", "ButtonLayoutScreen.cpp")
gfx_h_path = os.path.join("headers", "display", "GPGFX.h")
include_line = '#include "addons/hardcoded_macros.h"'

if not os.path.isfile(bls_path):
    print(f"[FEHLER] {bls_path} nicht gefunden!", file=sys.stderr)
    sys.exit(1)

invert_arg = ", 1"
if os.path.isfile(gfx_h_path):
    with open(gfx_h_path, "r", encoding="utf-8") as f:
        gfx_h = f.read()
    m_dt = re.search(r"drawText\s*\(([^)]*)\)", gfx_h)
    if m_dt and m_dt.group(1).count(",") < 3:
        invert_arg = ""
print(f"[INFO] GPGFX::drawText Invert-Parameter: {'aktiv (, 1)' if invert_arg else 'deaktiviert'}")

with open(bls_path, "r", encoding="utf-8") as f:
    bls = f.read()

if include_line not in bls:
    m_bls_inc = re.search(r'(#include\s+"ButtonLayoutScreen\.h"\s*\n)', bls)
    if m_bls_inc:
        bls = bls[: m_bls_inc.end()] + include_line + "\n" + bls[m_bls_inc.end() :]
    else:
        bls = include_line + "\n" + bls
    print(f"[OK] #include in {bls_path} eingefuegt.")

if "HardcodedMacros::getOledBanner" not in bls:
    m_draw = re.search(r"void\s+ButtonLayoutScreen::drawScreen\s*\([^)]*\)\s*\{", bls)
    if not m_draw:
        print(f"[FEHLER] ButtonLayoutScreen::drawScreen() in {bls_path} nicht gefunden!", file=sys.stderr)
        sys.exit(1)

    i = m_draw.end()
    depth = 1
    n = len(bls)
    while i < n and depth > 0:
        ch = bls[i]
        nxt = bls[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and bls[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (bls[i] == "*" and bls[i + 1] == "/"):
                i += 1
            i += 2
            continue
        if ch in ('"', "'"):
            q = ch
            i += 1
            while i < n and bls[i] != q:
                if bls[i] == "\\":
                    i += 1
                i += 1
            i += 1
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1

    if depth != 0:
        print(f"[FEHLER] Konnte Ende von drawScreen() in {bls_path} nicht bestimmen!", file=sys.stderr)
        sys.exit(1)

    oled_snippet = (
        "\n"
        "    // Hardcoded Macro Banks OLED-Status:\n"
        "    // 1. Dauerhafte Bank-Anzeige unten rechts (Zeile 6, Spalte 13, normal)\n"
        "    getRenderer()->drawText(13, 6, std::string(HardcodedMacros::getCurrentBankShortTag()));\n"
        "    // 2. 2-Sekunden-Wechselbanner oben (Zeile 0, volle Breite, invertiert)\n"
        "    if (const char* hcBanner = HardcodedMacros::getOledBanner()) {\n"
        f"        getRenderer()->drawText(0, 0, std::string(hcBanner){invert_arg});\n"
        "    }\n"
    )

    bls = bls[:i] + oled_snippet + bls[i:]
    with open(bls_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(bls)
    print(f"[OK] OLED-Statusanzeige in {bls_path} eingefuegt.")
else:
    print(f"[INFO] OLED-Statusanzeige in {bls_path} bereits vorhanden.")

print("[FERTIG] Patch 04 (OLED-Status) abgeschlossen.")
