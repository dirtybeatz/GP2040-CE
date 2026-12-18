#!/usr/bin/env bash
set -euo pipefail
shopt -s nullglob

# --- Standard-Konfiguration ---
DESC="GP2040-CE Custom Workflows & Pico2W Config"
PUBLIC=false            # true = öffentlicher Gist, false = Secret Gist
INCLUDE_EXTRAS=false    # true = inkl. FlatboxRev4, Haute42COSMOX, README_HAUTE42_S16 & SKILL.md
SKIP_SECRET_CHECK=false
DRY_RUN=false
GIST_ID_ARG=""
# ------------------------------

usage() {
  cat <<'EOF'
Verwendung: scripts/sync-gist.sh [OPTIONEN] [GIST_ID_ODER_URL]

Optionen:
  --id <ID|URL>         Bestehende Gist-ID oder URL angeben
  --extras              FlatboxRev4, Haute42COSMOX, README_HAUTE42_S16 & SKILL.md mitnehmen
  --public              Neuen Gist öffentlich anlegen (nur beim erstmaligen Erstellen)
  --dry-run             Nur Dateien sammeln und Secret-Check ausführen (kein Upload)
  --skip-secret-check   Secret-Prüfung überspringen (nur bei geprüftem Fehlalarm)
  -h, --help            Diese Hilfe anzeigen
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --id)
      [[ $# -ge 2 ]] || { echo "Fehler: --id benötigt einen Wert." >&2; exit 1; }
      GIST_ID_ARG="$2"
      shift 2
      ;;
    --extras)
      INCLUDE_EXTRAS=true
      shift
      ;;
    --public)
      PUBLIC=true
      shift
      ;;
    --dry-run)
      DRY_RUN=true
      shift
      ;;
    --skip-secret-check)
      SKIP_SECRET_CHECK=true
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    -*)
      echo "Fehler: Unbekannte Option '$1'." >&2
      usage >&2
      exit 1
      ;;
    *)
      GIST_ID_ARG="$1"
      shift
      ;;
  esac
done

command -v git >/dev/null 2>&1 || { echo "Fehler: git fehlt." >&2; exit 1; }
if [[ "$DRY_RUN" != true ]]; then
  command -v gh >/dev/null 2>&1 || { echo "Fehler: GitHub CLI (gh) fehlt." >&2; exit 1; }
  gh auth status >/dev/null 2>&1 || { echo "Fehler: Nicht eingeloggt. Starte zuerst: gh auth login" >&2; exit 1; }
fi

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [[ -z "$REPO_ROOT" ]]; then
  echo "Fehler: Bitte innerhalb des GP2040-CE Git-Repositories ausführen." >&2
  exit 1
fi
cd "$REPO_ROOT"

if [[ ! -d ".github/workflows" || ! -d "configs/Pico2W" ]]; then
  echo "Fehler: .github/workflows oder configs/Pico2W nicht im Repo-Root gefunden." >&2
  exit 1
fi

GIT_DIR="$(git rev-parse --git-dir)"
GIST_ID_FILE="$GIT_DIR/gist_id"
LEGACY_GIST_ID_FILE="$REPO_ROOT/.gist_id"

if [[ -f "$LEGACY_GIST_ID_FILE" ]] && ! git check-ignore -q "$LEGACY_GIST_ID_FILE" 2>/dev/null; then
  echo "WARNUNG: '$LEGACY_GIST_ID_FILE' liegt ungeschützt im Repo-Root." >&2
  echo "         Verschiebe sie nach '$GIST_ID_FILE' oder ergänze '.gist_id' in .gitignore." >&2
fi

TMP_DIR="$(mktemp -d)"
CLONE_DIR=""
cleanup() {
  rm -rf "$TMP_DIR"
  if [[ -n "$CLONE_DIR" && -d "$CLONE_DIR" ]]; then
    rm -rf "$CLONE_DIR"
  fi
}
trap cleanup EXIT

INDEX="$TMP_DIR/00_INDEX.md"
COMMIT="$(git rev-parse --short HEAD 2>/dev/null || echo "unbekannt")"
COMMIT_DATE="$(git log -1 --format=%ci 2>/dev/null || echo "unbekannt")"
REMOTE_URL="$(git config --get remote.origin.url 2>/dev/null || echo "lokal")"

{
  printf '# %s\n\n' "$DESC"
  printf -- '- **Commit:** `%s` (%s)\n\n' "$COMMIT" "$COMMIT_DATE"
  echo '| Gist-Datei | Originalpfad |'
  echo '| :--- | :--- |'
} > "$INDEX"

add_file() {
  local src="$1"
  local dst="$2"
  if [[ ! -f "$src" ]]; then
    echo "Übersprungen (nicht gefunden): $src"
    return 0
  fi
  if [[ ! -s "$src" ]]; then
    echo "Übersprungen (leere Datei): $src"
    return 0
  fi
  cp "$src" "$TMP_DIR/$dst"
  printf '| `%s` | `%s` |\n' "$dst" "$src" >> "$INDEX"
}

# 1. Aktuelle eigene Workflows (ohne cmake.yml, node.js.yml, sync-gist.yml & cleanup-repo.yml)
WORKFLOWS=(
  ".github/workflows/_build-core.yml"
  ".github/workflows/build-firmware.yml"
  ".github/workflows/flatbox_ultra.yml"
  ".github/workflows/haute42-s16.yml"
  ".github/workflows/build_pico2w_16macros.yml"
  ".github/workflows/build-16macros-ble.yml"
  ".github/workflows/gp2040-modular.yml"
  ".github/workflows/gp2040-modular-10macros.yml"
  ".github/workflows/tools-all-in-one.yml"
  ".github/workflows/validate-repo.yml"
  ".github/workflows/actionlint.yml"
)
for f in "${WORKFLOWS[@]}"; do
  base="$(basename "$f")"
  add_file "$f" "wf_${base#_}"
done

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

STAGED_FILES=("$TMP_DIR"/*)
if [[ ${#STAGED_FILES[@]} -le 1 ]]; then
  echo "Fehler: Keine Dateien zum Hochladen gefunden." >&2
  exit 1
fi

# 4. Präziser Secret-Check (analog zu sync-gist.yml, Fail-Closed)
if [[ "$SKIP_SECRET_CHECK" == true ]]; then
  echo "WARNUNG: Secret-Prüfung per --skip-secret-check übersprungen."
else
  PYTHON_BIN=""
  if command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="python3"
  elif command -v python >/dev/null 2>&1; then
    PYTHON_BIN="python"
  else
    echo "Fehler: python3/python nicht gefunden – Secret-Check kann nicht ausgeführt werden. Abbruch." >&2
    exit 1
  fi

  echo "Prüfe gestagte Dateien auf mögliche Klartext-Zugangsdaten..."
  STAGE_DIR="$TMP_DIR" "$PYTHON_BIN" - <<'PY'
import os
import re
import sys
from pathlib import Path

stage_dir = Path(os.environ["STAGE_DIR"])
patterns = [
    re.compile(r"\b(?:ghp_|github_pat_|gho_|ghu_|ghs_|ghr_)[A-Za-z0-9_]{10,}"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"),
    re.compile(r"""(?:password|passwd|ssid|api_key|secret_key|token)\s*[:=]\s*['"]([^$'"\s][^'"]*)['"]""", re.I),
    re.compile(r"""(?:set\s*\(|#define\s+)(?:WIFI_SSID|WIFI_PASSWORD)\s+['"]([^$'"\s][^'"]*)['"]""", re.I),
    re.compile(r"""-D(?:WIFI_SSID|WIFI_PASSWORD)=(?:\\?['"])?([^$'"\\\s)"]+)""", re.I),
]
ignore_re = re.compile(r"\$\{\{\s*secrets\.|\$ENV\{")

hits = []
for p in sorted(stage_dir.iterdir()):
    if not p.is_file() or p.name == "00_INDEX.md":
        continue
    text = p.read_text(encoding="utf-8", errors="replace")
    for lineno, line in enumerate(text.splitlines(), 1):
        if ignore_re.search(line):
            continue
        if any(rx.search(line) for rx in patterns):
            hits.append(f"  - {p.name}:{lineno}")

if hits:
    print("FEHLER: Mögliche Klartext-Zugangsdaten gefunden (Datei:Zeile):", file=sys.stderr)
    print("\n".join(hits), file=sys.stderr)
    print("Upload abgebrochen. Nach manueller Prüfung ggf. mit --skip-secret-check starten.", file=sys.stderr)
    sys.exit(1)

print("OK: Keine verdächtigen Klartext-Zugangsdaten gefunden.")
PY
fi

# 5. Gist-ID auflösen & bereinigen
RAW_ID="$GIST_ID_ARG"
if [[ -z "$RAW_ID" && -f "$GIST_ID_FILE" ]]; then
  RAW_ID="$(cat "$GIST_ID_FILE")"
elif [[ -z "$RAW_ID" && -f "$LEGACY_GIST_ID_FILE" ]]; then
  RAW_ID="$(cat "$LEGACY_GIST_ID_FILE")"
fi

GIST_ID="$(printf '%s' "$RAW_ID" | tr -d '[:space:]')"
GIST_ID="${GIST_ID%%#*}"
GIST_ID="${GIST_ID%%\?*}"
GIST_ID="${GIST_ID%/}"
GIST_ID="${GIST_ID##*/}"

if [[ -n "$GIST_ID" && ! "$GIST_ID" =~ ^[a-fA-F0-9]+$ ]]; then
  echo "Fehler: Ungültige Gist-ID '$GIST_ID'." >&2
  exit 1
fi

if [[ "$DRY_RUN" == true ]]; then
  echo ""
  echo "=== DRY-RUN abgeschlossen (kein Upload) ==="
  echo "Ziel-Gist-ID: ${GIST_ID:-<neu erstellen>}"
  echo "Gestagte Dateien (${#STAGED_FILES[@]}):"
  ls -lh "$TMP_DIR"
  exit 0
fi

# 6. Gist erstellen oder bestehenden Gist aktualisieren
if [[ -z "$GIST_ID" ]]; then
  FLAGS=(-d "$DESC")
  [[ "$PUBLIC" == true ]] && FLAGS+=(--public)
  URL="$(gh gist create "${FLAGS[@]}" "${STAGED_FILES[@]}" | tail -n 1 | tr -d '\r\n')"
  NEW_ID="${URL##*/}"
  printf '%s\n' "$NEW_ID" > "$GIST_ID_FILE"
  echo "Neuer Gist erstellt: $URL"
  echo "Gist-ID sicher gespeichert in: $GIST_ID_FILE (nicht von Git verfolgt)."
else
  CLONE_DIR="$(mktemp -d)"
  gh gist clone "$GIST_ID" "$CLONE_DIR"
  find "$CLONE_DIR" -maxdepth 1 -type f -delete
  cp "${STAGED_FILES[@]}" "$CLONE_DIR"/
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
  printf '%s\n' "$GIST_ID" > "$GIST_ID_FILE"
fi