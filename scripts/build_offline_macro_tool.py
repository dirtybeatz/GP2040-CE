#!/usr/bin/env python3
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

PLACEHOLDER = "/*__EMBEDDED_PAYLOAD__*/ null"


def main() -> int:
    template_path = Path(os.environ.get("OFFLINE_TOOL_TEMPLATE", "tools/gp2040-macro-editor.html"))
    macros_dir = Path(os.environ.get("MACROS_DIR", "macros"))
    out_path = Path(os.environ.get("OFFLINE_TOOL_OUT", "release_bundle/GP2040-CE-Offline-Macro-Tool.html"))

    if not template_path.is_file():
        print(f"Hinweis: '{template_path}' nicht gefunden – ueberspringe Offline-Makro-Tool.")
        return 0

    html = template_path.read_text(encoding="utf-8")
    if PLACEHOLDER not in html:
        print(f"::error::Platzhalter '{PLACEHOLDER}' fehlt in {template_path}!", file=sys.stderr)
        return 1

    banks_data = None
    banks_file = macros_dir / "banks.json"
    if banks_file.is_file():
        banks_data = json.loads(banks_file.read_text(encoding="utf-8"))

    library = {}
    if macros_dir.is_dir():
        for json_file in sorted(macros_dir.glob("*.json")):
            try:
                library[json_file.name] = json.loads(json_file.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                print(f"::warning::Ueberspringe ungueltige JSON-Datei {json_file}: {exc}")

    payload = {
        "meta": {
            "tag": os.environ.get("RELEASE_TAG_LABEL", ""),
            "boards": os.environ.get("BOARDS_CSV", ""),
            "commit": os.environ.get("GITHUB_SHA", ""),
            "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        },
        "banks": banks_data,
        "library": library,
    }

    # "</" escapen, damit kein JSON-String den <script>-Tag vorzeitig schliesst
    serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    bundled_html = html.replace(PLACEHOLDER, serialized, 1)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(bundled_html, encoding="utf-8")
    print(f"Offline-Makro-Tool erzeugt: {out_path} ({len(library)} JSON-Dateien eingebettet)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
