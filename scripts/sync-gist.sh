#!/usr/bin/env bash
set -euo pipefail

# --- Konfiguration ---
DESC="GP2040-CE Custom Workflows & Pico2W Config"
PUBLIC=false          # true = öffentlicher Gist, false = Secret Gist
INCLUDE_EXTRAS=false  # true = inkl. FlatboxRev4, Haute42COSMOX, README_HAUTE42_S16 & SKILL.md
GIST_ID_FILE=".gist_id"
# ---------------------

command -v gh >/dev/null 2>&1 || { echo "Fehler: GitHub CLI (gh) fehlt."; exit 1; }
gh auth status >/dev/null 2>&1 || { echo "Fehler: Nicht eingeloggt. Starte zuerst: gh auth login"; exit 1; }

if [[ ! -d ".github/workflows" || ! -d "configs/Pico2W" ]]; then
  echo "Fehler: Bitte im Hauptverzeichnis des GP2040-CE-Repos ausführen."
  exit 1
fi

TMP_DIR=$(mktemp -d)
CLONE_DIR=""
trap 'rm -rf "$TMP_DIR" "$CLONE_DIR"' EXIT

INDEX="$TMP_DIR/00_INDEX.md"
COMMIT=$(git rev-parse --short HEAD 2>/dev/null || echo "unbekannt")
COMMIT_DATE=$(git log -1 --format=%ci 2>/dev/null || echo "unbekannt")

{
  echo "# $DESC"
  echo ""
  echo "- **Commit:** \`$COMMIT\` ($COMMIT_DATE)"
  echo ""
  echo "| Gist-Datei | Originalpfad |"
  echo "| :--- | :--- |"
} > "$INDEX"

add_file() {
  local src="$1"
  local dst="$2"
  if [[ -f "$src" ]]; then
    cp "$src" "$TMP_DIR/$dst"
    echo "| \`$dst\` | \`$src\` |" >> "$INDEX"
  else
    echo "Übersprungen (nicht gefunden): $src"
  fi
}

# 1. Eigene Workflows (ohne cmake.yml & node.js.yml)
WORKFLOWS=(
  ".github/workflows/_build-core.yml"
  ".github/workflows/gp2040-modular.yml"
  ".github/workflows/gp2040-modular-10macros.yml"
  ".github/workflows/gp2040-modular-sideswap.yml"
  ".github/workflows/flatbox_ultra_8macros.yml"
  ".github/workflows/build_pico2w_16macros.yml"
  ".github/workflows/build-16macros-ble.yml"
  ".github/workflows/deploy-layout-viewer.yml"
  ".github/workflows/import-layout-viewer.yml"
)
for f in "${WORKFLOWS[@]}"; do
  add_file "$f" "wf_$(basename "$f")"
done

# Workflows mit bereinigten Dateinamen
add_file ".github/workflows/gp2040-modular-sideswap-haute42-s16.yml.yaml" \
         "wf_gp2040-modular-sideswap-haute42-s16.yml"
add_file ".github/workflows/GP2040-CE Modular Build + P1P2 Side-Swap (Haute42 S16  Variable GPIO.yaml" \
         "wf_haute42-s16-variable-gpio.yml"

# 2. Pico2W-Konfiguration
for f in configs/Pico2W/*; do
  [[ -f "$f" ]] && add_file "$f" "pico2w_$(basename "$f")"
done

# 3. Optionale Extras
if [[ "$INCLUDE_EXTRAS" == true ]]; then
  add_file "configs/FlatboxRev4/BoardConfig.h" "flatboxrev4_BoardConfig.h"
  add_file "configs/FlatboxRev4/flatboxrev4.h" "flatboxrev4_flatboxrev4.h"
  add_file "configs/Haute42COSMOX/BoardConfig.h" "haute42_BoardConfig.h"
  add_file "README_HAUTE42_S16.md" "README_HAUTE42_S16.md"
  add_file ".github/skills/dirty-skill-dirty/SKILL.md" "01_SKILL.md"
fi

# 4. Secret-Check (ignoriert ${{ secrets.* }} und 00_INDEX.md)
echo "Prüfe auf mögliche Zugangsdaten..."
MATCHES=$(grep -rnEi "password|passwd|ssid|token|secret|api_key|ghp_|github_pat_" "$TMP_DIR" \
  --exclude="00_INDEX.md" | grep -vE '\$\{\{\s*secrets\.' || true)

if [[ -n "$MATCHES" ]]; then
  echo "WARNUNG – verdächtige Stellen gefunden:"
  echo "$MATCHES"
  read -r -p "Trotzdem hochladen? (j/N): " confirm
  [[ "$confirm" =~ ^[jJyY]$ ]] || { echo "Abgebrochen."; exit 1; }
fi

# 5. Gist erstellen oder bestehenden Gist aktualisieren
GIST_ID="${1:-}"
if [[ -z "$GIST_ID" && -f "$GIST_ID_FILE" ]]; then
  GIST_ID=$(tr -d '[:space:]' < "$GIST_ID_FILE")
fi
GIST_ID="${GIST_ID##*/}"

if [[ -z "$GIST_ID" ]]; then
  FLAGS=(-d "$DESC")
  [[ "$PUBLIC" == true ]] && FLAGS+=(--public)
  URL=$(gh gist create "${FLAGS[@]}" "$TMP_DIR"/* | tail -n 1 | tr -d '\r\n')
  echo "${URL##*/}" > "$GIST_ID_FILE"
  echo "Neuer Gist erstellt: $URL"
  echo "ID in $GIST_ID_FILE gespeichert – nächster Aufruf aktualisiert diesen Gist."
else
  CLONE_DIR=$(mktemp -d)
  gh gist clone "$GIST_ID" "$CLONE_DIR"
  find "$CLONE_DIR" -maxdepth 1 -type f -delete
  cp "$TMP_DIR"/* "$CLONE_DIR"/
  (
    cd "$CLONE_DIR"
    git add -A
    if git diff --cached --quiet; then
      echo "Keine Änderungen – Gist ist bereits aktuell."
    else
      git commit -m "Sync from GP2040-CE ($COMMIT)"
      git push
      echo "Gist aktualisiert: https://gist.github.com/$GIST_ID"
    fi
  )
fi
