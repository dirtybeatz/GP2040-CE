#!/usr/bin/env python3
"""Wendet alle Workflow-Sicherheits-, Gist- und Actionlint-Fixes in einem Lauf an."""

from __future__ import annotations

import argparse
import os
import shutil
import stat
import sys
from pathlib import Path

SYNC_GIST_SH = r'''#!/usr/bin/env bash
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
    --extras) INCLUDE_EXTRAS=true; shift ;;
    --public) PUBLIC=true; shift ;;
    --dry-run) DRY_RUN=true; shift ;;
    --skip-secret-check) SKIP_SECRET_CHECK=true; shift ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "Fehler: Unbekannte Option '$1'." >&2; usage >&2; exit 1 ;;
    *) GIST_ID_ARG="$1"; shift ;;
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
)
for f in "${WORKFLOWS[@]}"; do
  base="$(basename "$f")"
  add_file "$f" "wf_${base#_}"
done

for f in configs/Pico2W/*; do
  [[ -f "$f" ]] && add_file "$f" "pico2w_$(basename "$f")"
done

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
    re.compile(r"(?:password|passwd|ssid|api_key|secret_key|token)\s*[:=]\s*['\"]([^$'\"\s][^'\"]*)['\"]", re.I),
    re.compile(r"(?:set\s*\(|#define\s+)(?:WIFI_SSID|WIFI_PASSWORD)\s+['\"]([^$'\"\s][^'\"]*)['\"]", re.I),
    re.compile(r"-D(?:WIFI_SSID|WIFI_PASSWORD)=(?:\\?['\"])?([^$'\"\\\s)\"]+)", re.I),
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
'''

SYNC_GIST_YML = r'''name: Sync Custom Configs to Gist

on:
  push:
    branches:
      - main
    paths:
      - '.github/workflows/**'
      - 'configs/Pico2W/**'
  workflow_dispatch:
    inputs:
      gist_id:
        description: 'Bestehende Gist-ID oder URL (leer = Variable GIST_ID nutzen oder neu erstellen)'
        required: false
        default: ''
        type: string
      public:
        description: 'Öffentlicher Gist? (nur beim ersten Erstellen relevant)'
        required: false
        default: false
        type: boolean
      include_extras:
        description: 'Extras mitnehmen (FlatboxRev4, Haute42COSMOX, README_HAUTE42_S16, SKILL.md)'
        required: false
        default: false
        type: boolean
      dry_run:
        description: 'Testlauf (nur Dateien sammeln & Secret-Check, kein Upload)'
        required: false
        default: false
        type: boolean
      skip_secret_check:
        description: 'Secret-Prüfung überspringen (nur bei geprüftem Fehlalarm aktivieren)'
        required: false
        default: false
        type: boolean
      description:
        description: 'Gist-Beschreibung'
        required: false
        default: 'GP2040-CE Custom Workflows & Pico2W Config'
        type: string

permissions:
  contents: read

concurrency:
  group: sync-gist-${{ github.ref }}
  cancel-in-progress: false

jobs:
  sync-gist:
    runs-on: ubuntu-latest
    steps:
      - name: Repository auschecken
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: GIST_TOKEN prüfen
        if: ${{ inputs.dry_run != true }}
        env:
          GIST_TOKEN: ${{ secrets.GIST_TOKEN }}
        run: |
          if [[ -z "$GIST_TOKEN" ]]; then
            echo "::error::Repository-Secret 'GIST_TOKEN' fehlt. Bitte unter Settings -> Secrets and variables -> Actions anlegen (classic PAT mit Scope 'gist')."
            exit 1
          fi

      - name: Dateien sammeln & umbenennen
        env:
          GIST_DESC: ${{ inputs.description || 'GP2040-CE Custom Workflows & Pico2W Config' }}
          INCLUDE_EXTRAS: ${{ inputs.include_extras || 'false' }}
        run: |
          shopt -s nullglob
          STAGE_DIR="$RUNNER_TEMP/gist_files"
          rm -rf "$STAGE_DIR"
          mkdir -p "$STAGE_DIR"

          INDEX="$STAGE_DIR/00_INDEX.md"
          COMMIT=$(git rev-parse --short HEAD)
          COMMIT_DATE=$(git log -1 --format=%ci)

          {
            printf '# %s\n\n' "$GIST_DESC"
            # shellcheck disable=SC2016
            printf -- '- **Repository:** `%s`\n' "$GITHUB_REPOSITORY"
            # shellcheck disable=SC2016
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
            cp "$src" "$STAGE_DIR/$dst"
            # shellcheck disable=SC2016
            printf '| `%s` | `%s` |\n' "$dst" "$src" >> "$INDEX"
          }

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
          )
          for f in "${WORKFLOWS[@]}"; do
            base="$(basename "$f")"
            add_file "$f" "wf_${base#_}"
          done

          for f in configs/Pico2W/*; do
            [[ -f "$f" ]] && add_file "$f" "pico2w_$(basename "$f")"
          done

          if [[ "$INCLUDE_EXTRAS" == "true" ]]; then
            add_file "configs/FlatboxRev4/BoardConfig.h" "flatboxrev4_BoardConfig.h"
            add_file "configs/FlatboxRev4/flatboxrev4.h" "flatboxrev4_flatboxrev4.h"
            add_file "configs/Haute42COSMOX/BoardConfig.h" "haute42_BoardConfig.h"
            add_file "README_HAUTE42_S16.md" "README_HAUTE42_S16.md"
            add_file ".github/skills/dirty-skill-dirty/SKILL.md" "01_SKILL.md"
          fi

          ls -lh "$STAGE_DIR"

      - name: Auf mögliche echte Zugangsdaten prüfen
        env:
          SKIP_CHECK: ${{ inputs.skip_secret_check || 'false' }}
          STAGE_DIR: ${{ runner.temp }}/gist_files
        run: |
          if [[ "$SKIP_CHECK" == "true" ]]; then
            echo "::warning::Secret-Prüfung per Option übersprungen."
            exit 0
          fi

          python3 - <<'PY'
          import os
          import re
          from pathlib import Path

          stage_dir = Path(os.environ["STAGE_DIR"])
          patterns = [
              re.compile(r"\b(?:ghp_|github_pat_|gho_|ghu_|ghs_|ghr_)[A-Za-z0-9_]{10,}"),
              re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
              re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"),
              re.compile(r"(?:password|passwd|ssid|api_key|secret_key|token)\s*[:=]\s*['\"]([^$'\"\s][^'\"]*)['\"]", re.I),
              re.compile(r"(?:set\s*\(|#define\s+)(?:WIFI_SSID|WIFI_PASSWORD)\s+['\"]([^$'\"\s][^'\"]*)['\"]", re.I),
              re.compile(r"-D(?:WIFI_SSID|WIFI_PASSWORD)=(?:\\?['\"])?([^$'\"\\\s)\"]+)", re.I),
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
                      hits.append(f"{p.name}:{lineno}")

          if hits:
              print("::error::Mögliche echte Zugangsdaten gefunden (Datei:Zeile) – bitte prüfen:")
              print("\n".join(hits))
              print("Falls es nur Platzhalter sind, starte den Workflow erneut mit aktiviertem 'skip_secret_check'.")
              raise SystemExit(1)

          print("Keine verdächtigen Zugangsdaten gefunden.")
          PY

      - name: Dry-Run Zusammenfassung schreiben
        if: ${{ inputs.dry_run == true }}
        run: |
          STAGE_DIR="$RUNNER_TEMP/gist_files"
          FILES_COUNT=$(find "$STAGE_DIR" -maxdepth 1 -type f | wc -l)
          {
            echo "## Gist-Sync: DRY-RUN (kein Upload)"
            echo ""
            echo "- **Gestagte Dateien:** $FILES_COUNT (inkl. \`00_INDEX.md\`)"
            echo "- **Commit:** \`$(git rev-parse --short HEAD)\`"
            echo ""
            cat "$STAGE_DIR/00_INDEX.md"
          } >> "$GITHUB_STEP_SUMMARY"

      - name: Gist erstellen oder aktualisieren
        if: ${{ inputs.dry_run != true }}
        env:
          GH_TOKEN: ${{ secrets.GIST_TOKEN }}
          INPUT_GIST_ID: ${{ inputs.gist_id }}
          VAR_GIST_ID: ${{ vars.GIST_ID }}
          GIST_DESC: ${{ inputs.description || 'GP2040-CE Custom Workflows & Pico2W Config' }}
          GIST_PUBLIC: ${{ inputs.public || 'false' }}
        run: |
          RAW_ID="${INPUT_GIST_ID:-$VAR_GIST_ID}"
          GIST_ID="$(printf '%s' "$RAW_ID" | tr -d '[:space:]')"
          GIST_ID="${GIST_ID%%#*}"
          GIST_ID="${GIST_ID%%\?*}"
          GIST_ID="${GIST_ID%/}"
          GIST_ID="${GIST_ID##*/}"

          if [[ -n "$GIST_ID" && ! "$GIST_ID" =~ ^[a-fA-F0-9]+$ ]]; then
            echo "::error::Ungültige Gist-ID '${GIST_ID}'."
            exit 1
          fi

          export STAGE_DIR="$RUNNER_TEMP/gist_files"
          export PAYLOAD_PATH="$RUNNER_TEMP/payload.json"
          export EXISTING_PATH="$RUNNER_TEMP/existing.json"
          export RESULT_PATH="$RUNNER_TEMP/result.json"
          export META_PATH="$RUNNER_TEMP/meta.env"

          if [[ -z "$GIST_ID" ]]; then
            if [[ "$GITHUB_EVENT_NAME" == "push" ]]; then
              echo "::error::Repository-Variable 'GIST_ID' fehlt. Bei automatischen Push-Läufen wird kein neuer Gist angelegt, um Duplikate zu vermeiden."
              exit 1
            fi
            export MODE="create"
          else
            export MODE="update"
            if ! gh api "/gists/${GIST_ID}" > "$EXISTING_PATH"; then
              echo "::error::Gist '${GIST_ID}' nicht gefunden oder GIST_TOKEN hat keinen Zugriff."
              exit 1
            fi
          fi

          python3 - <<'PY'
          import json
          import os
          import sys
          from pathlib import Path

          stage_dir = Path(os.environ["STAGE_DIR"])
          payload_path = Path(os.environ["PAYLOAD_PATH"])
          existing_path = Path(os.environ["EXISTING_PATH"])
          meta_path = Path(os.environ["META_PATH"])
          desc = os.environ["GIST_DESC"]
          is_public = os.environ["GIST_PUBLIC"].lower() == "true"
          mode = os.environ["MODE"]

          new_files = {}
          for p in sorted(stage_dir.iterdir()):
              if not p.is_file():
                  continue
              content = p.read_text(encoding="utf-8", errors="replace")
              if content == "":
                  continue
              new_files[p.name] = content

          if len(new_files) <= 1:
              print("Keine gültigen Dateien zum Hochladen gefunden.", file=sys.stderr)
              sys.exit(1)

          if mode == "create":
              payload = {
                  "description": desc,
                  "public": is_public,
                  "files": {name: {"content": c} for name, c in new_files.items()},
              }
              payload_path.write_text(json.dumps(payload), encoding="utf-8")
              has_changes = True
          else:
              existing = json.loads(existing_path.read_text(encoding="utf-8"))
              old_files = existing.get("files", {})
              files_patch = {}

              for name, content in new_files.items():
                  old = old_files.get(name)
                  if old is None or old.get("truncated") or old.get("content") != content:
                      files_patch[name] = {"content": content}

              for old_name in old_files:
                  if old_name not in new_files:
                      files_patch[old_name] = None

              desc_changed = (existing.get("description") or "") != desc
              has_changes = bool(files_patch or desc_changed)
              if has_changes:
                  payload = {"description": desc}
                  if files_patch:
                      payload["files"] = files_patch
                  payload_path.write_text(json.dumps(payload), encoding="utf-8")

          meta_path.write_text(
              f"FILES_COUNT={len(new_files)}\nHAS_CHANGES={'true' if has_changes else 'false'}\n",
              encoding="utf-8",
          )
          PY

          # shellcheck disable=SC1090
          source "$META_PATH"

          if [[ "$MODE" == "create" ]]; then
            gh api /gists --method POST --input "$PAYLOAD_PATH" > "$RESULT_PATH"
            FINAL_ID=$(jq -r '.id' "$RESULT_PATH")
            GIST_URL=$(jq -r '.html_url' "$RESULT_PATH")
            IS_PUBLIC=$(jq -r '.public' "$RESULT_PATH")
            STATUS="Neu erstellt"
          elif [[ "$HAS_CHANGES" == "true" ]]; then
            gh api "/gists/${GIST_ID}" --method PATCH --input "$PAYLOAD_PATH" > "$RESULT_PATH"
            FINAL_ID="$GIST_ID"
            GIST_URL=$(jq -r '.html_url' "$RESULT_PATH")
            IS_PUBLIC=$(jq -r '.public' "$RESULT_PATH")
            STATUS="Aktualisiert"
          else
            FINAL_ID="$GIST_ID"
            GIST_URL=$(jq -r '.html_url' "$EXISTING_PATH")
            IS_PUBLIC=$(jq -r '.public' "$EXISTING_PATH")
            STATUS="Bereits aktuell (keine Änderungen)"
          fi

          if [[ "$IS_PUBLIC" == "true" ]]; then
            VISIBILITY_LABEL="Öffentlich"
            DISPLAY_URL="$GIST_URL"
            DISPLAY_ID="\`$FINAL_ID\`"
            echo "Status: $STATUS"
            echo "Gist-URL: $GIST_URL"
            echo "Gist-ID: $FINAL_ID"
          else
            VISIBILITY_LABEL="Secret Gist"
            echo "::add-mask::$FINAL_ID"
            MASKED_ID="${FINAL_ID:0:4}…${FINAL_ID: -4}"
            DISPLAY_URL="_Secret Gist (zum Schutz ausgeblendet – abrufbar unter https://gist.github.com/ im eingeloggten Konto)_"
            DISPLAY_ID="\`$MASKED_ID\` (maskiert)"
            echo "Status: $STATUS (Secret Gist – URL & ID im Log ausgeblendet)"
          fi

          {
            echo "## Gist-Sync: $STATUS"
            echo ""
            echo "| Feld | Wert |"
            echo "| :--- | :--- |"
            echo "| **Auslöser** | \`$GITHUB_EVENT_NAME\` |"
            echo "| **Sichtbarkeit** | $VISIBILITY_LABEL |"
            echo "| **URL** | $DISPLAY_URL |"
            echo "| **Gist-ID** | $DISPLAY_ID |"
            echo "| **Dateien** | $FILES_COUNT (inkl. \`00_INDEX.md\`) |"
            echo "| **Commit** | \`$(git rev-parse --short HEAD)\` |"
            if [[ "$MODE" == "create" ]]; then
              echo ""
              echo "> **Tipp für Updates:** Kopiere die neue Gist-ID aus deiner Gist-Übersicht auf gist.github.com und speichere sie unter **Settings → Secrets and variables → Actions → Variables** als \`GIST_ID\`."
            fi
          } >> "$GITHUB_STEP_SUMMARY"
'''

VALIDATE_REPO_YML = r'''name: Validate Macros & Workflows

on:
  push:
    paths:
      - "Makros/**"
      - "macros/**"
      - "**.json"
      - "tools/macro-validator.js"
      - ".github/workflows/**"
      - ".github/actionlint.yaml"
      - "scripts/validate_repo.py"
  pull_request:
    paths:
      - "Makros/**"
      - "macros/**"
      - "**.json"
      - "tools/macro-validator.js"
      - ".github/workflows/**"
      - ".github/actionlint.yaml"
      - "scripts/validate_repo.py"
  workflow_dispatch:
    inputs:
      strict:
        description: "Warnungen ebenfalls als Fehler werten"
        type: boolean
        default: false

permissions:
  contents: read

concurrency:
  group: validate-repo-${{ github.ref }}
  cancel-in-progress: true

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - name: Repository auschecken
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: JSON-Syntax & SOCD-Check (Shared Validator)
        shell: bash
        run: |
          if [ -d "macros" ]; then
            node tools/macro-validator.js --macros-dir macros --all-json
            if [ -d "Makros" ]; then
              node tools/macro-validator.js --macros-dir Makros
            fi
          else
            node tools/macro-validator.js --macros-dir Makros --all-json
          fi

      - name: Python einrichten
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: PyYAML installieren
        shell: bash
        run: python -m pip install --disable-pip-version-check "pyyaml>=6.0,<7"

      - name: Makro-Struktur & Workflows prüfen (validate_repo.py)
        shell: bash
        env:
          STRICT_MODE: ${{ inputs.strict }}
        run: |
          ARGS=(--summary-file "$GITHUB_STEP_SUMMARY")
          if [ "$STRICT_MODE" = "true" ]; then
            ARGS=(--strict "${ARGS[@]}")
          fi
          python scripts/validate_repo.py "${ARGS[@]}"

      - name: Tiefenprüfung der Workflows mit actionlint (gepinnte Version)
        shell: bash
        env:
          ACTIONLINT_VERSION: "v1.7.7"
        run: |
          go install "github.com/rhysd/actionlint/cmd/actionlint@${ACTIONLINT_VERSION}"
          "$(go env GOPATH)/bin/actionlint" -version
          "$(go env GOPATH)/bin/actionlint" -color
'''


def read_lf(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def write_lf(path: Path, content: str, dry_run: bool, executable: bool = False) -> bool:
    old = read_lf(path) if path.is_file() else None
    if old == content:
        print(f"[SKIP] {path.as_posix()} (bereits aktuell)")
        return False
    print(f"[{'DRY' if dry_run else 'OK'}]   {path.as_posix()} aktualisiert")
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
        if executable and os.name != "nt":
            path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return True


def remove_file(path: Path, dry_run: bool, reason: str) -> bool:
    if not path.is_file():
        return False
    print(f"[{'DRY' if dry_run else 'DEL'}]  {path.as_posix()} ({reason})")
    if not dry_run:
        path.unlink()
    return True


def patch_build_core(root: Path, dry_run: bool) -> None:
    path = root / ".github/workflows/_build-core.yml"
    if not path.is_file():
        print(f"[WARN] {path.as_posix()} nicht gefunden – übersprungen")
        return
    txt = read_lf(path)

    # 1) Opt-in Input inject_wifi_secrets
    if "inject_wifi_secrets:" not in txt:
        anchor = (
            "      side_swap_oled_mode:\n"
            "        required: false\n"
            '        default: "bottom-right"\n'
            "        type: string\n"
        )
        add = (
            "      inject_wifi_secrets:\n"
            '        description: "WLAN-Secrets (WIFI_SSID/WIFI_PASSWORD) in Build injizieren (nur fuer Pico 2 W mit WLAN)"\n'
            "        required: false\n"
            "        default: false\n"
            "        type: boolean\n"
        )
        assert anchor in txt, "_build-core.yml: Anker für side_swap_oled_mode nicht gefunden"
        txt = txt.replace(anchor, anchor + add, 1)

    # 2) Public-Repo-Blocker als erster Step
    if "keine WLAN-Secrets in oeffentlichen Repos" not in txt:
        anchor = "    steps:\n      - name: Repository auschecken (flach fuer Vorab-Pruefung)\n"
        blocker = (
            "    steps:\n"
            "      - name: Sicherheitspruefung (keine WLAN-Secrets in oeffentlichen Repos)\n"
            "        if: ${{ inputs.inject_wifi_secrets }}\n"
            "        shell: bash\n"
            "        env:\n"
            "          REPO_PRIVATE: ${{ github.event.repository.private }}\n"
            "        run: |\n"
            '          if [ "$REPO_PRIVATE" != "true" ]; then\n'
            '            echo "::error::Abbruch: inject_wifi_secrets=true ist in einem oeffentlichen Repository blockiert, da Actions-Artefakte (.uf2) oeffentlich herunterladbar sind. Stelle das Repo zuerst auf Private um."\n'
            "            exit 1\n"
            "          fi\n\n"
            "      - name: Repository auschecken (flach fuer Vorab-Pruefung)\n"
        )
        assert anchor in txt, "_build-core.yml: Anker für prepare-matrix steps nicht gefunden"
        txt = txt.replace(anchor, blocker, 1)

    # 3) SC2086 Fix in Patch 06 (GUARD_ARGS Array statt $GUARD_FLAG)
    old_guard = (
        '          GUARD_FLAG=""\n'
        '          if [ "$SIDE_SWAP_GUARD" = "true" ]; then\n'
        '            GUARD_FLAG="--guard-boardconfig"\n'
        "          fi\n"
        '          echo "Gefundenes Skript: $SCRIPT (Trigger: $SIDE_SWAP_TRIGGER, GPIO: $SIDE_SWAP_GPIO_PIN, OLED: $SIDE_SWAP_OLED_MODE)"\n'
        '          python3 "$SCRIPT" \\\n'
        '            --trigger "$SIDE_SWAP_TRIGGER" \\\n'
        '            --gpio-pin "$SIDE_SWAP_GPIO_PIN" \\\n'
        '            --oled-mode "$SIDE_SWAP_OLED_MODE" \\\n'
        '            --board "$TARGET_BOARD" \\\n'
        "            --banner-ms 2000 \\\n"
        "            $GUARD_FLAG\n"
    )
    new_guard = (
        "          GUARD_ARGS=()\n"
        '          if [ "$SIDE_SWAP_GUARD" = "true" ]; then\n'
        "            GUARD_ARGS+=(--guard-boardconfig)\n"
        "          fi\n"
        '          echo "Gefundenes Skript: $SCRIPT (Trigger: $SIDE_SWAP_TRIGGER, GPIO: $SIDE_SWAP_GPIO_PIN, OLED: $SIDE_SWAP_OLED_MODE)"\n'
        '          python3 "$SCRIPT" \\\n'
        '            --trigger "$SIDE_SWAP_TRIGGER" \\\n'
        '            --gpio-pin "$SIDE_SWAP_GPIO_PIN" \\\n'
        '            --oled-mode "$SIDE_SWAP_OLED_MODE" \\\n'
        '            --board "$TARGET_BOARD" \\\n'
        "            --banner-ms 2000 \\\n"
        '            "${GUARD_ARGS[@]}"\n'
    )
    if old_guard in txt:
        txt = txt.replace(old_guard, new_guard, 1)

    # 4) WLAN-Secrets im Custom Patch-Hook eingrenzen
    old_hook = (
        "        env:\n"
        "          CUSTOM_PATCH_COMMAND: ${{ fromJSON(needs.prepare-matrix.outputs.config).custom_patch_command }}\n"
        "          WIFI_SSID: ${{ secrets.WIFI_SSID }}\n"
        "          WIFI_PASSWORD: ${{ secrets.WIFI_PASSWORD }}\n"
        "        run: |\n"
        '          CMD="$CUSTOM_PATCH_COMMAND"\n'
    )
    new_hook = (
        "        env:\n"
        "          CUSTOM_PATCH_COMMAND: ${{ fromJSON(needs.prepare-matrix.outputs.config).custom_patch_command }}\n"
        "          INJECT_WIFI_SECRETS: ${{ inputs.inject_wifi_secrets }}\n"
        "          WIFI_SSID: ${{ inputs.inject_wifi_secrets && secrets.WIFI_SSID || '' }}\n"
        "          WIFI_PASSWORD: ${{ inputs.inject_wifi_secrets && secrets.WIFI_PASSWORD || '' }}\n"
        "        run: |\n"
        '          if [ "$INJECT_WIFI_SECRETS" != "true" ]; then\n'
        "            unset WIFI_SSID WIFI_PASSWORD\n"
        "          fi\n"
        '          CMD="$CUSTOM_PATCH_COMMAND"\n'
    )
    if old_hook in txt:
        txt = txt.replace(old_hook, new_hook, 1)

    # 5) WLAN-Secrets im CMake-Build eingrenzen
    old_cmake = (
        "        env:\n"
        "          EXTRA_CMAKE_ARGS: ${{ fromJSON(needs.prepare-matrix.outputs.config).extra_cmake_args }}\n"
        "          WIFI_SSID: ${{ secrets.WIFI_SSID }}\n"
        "          WIFI_PASSWORD: ${{ secrets.WIFI_PASSWORD }}\n"
        "        run: |\n"
        "          rm -rf www/build www/dist\n"
        "          CMAKE_ARGS=(\n"
        '            -DGP2040_BOARDCONFIG="$TARGET_BOARD"\n'
        "            -DCMAKE_BUILD_TYPE=Release\n"
        '            -DPICO_SDK_PATH="$HOME/pico-sdk"\n'
        "            -DPICO_SDK_FETCH_FROM_GIT=OFF\n"
        "          )\n"
        '          if [ -n "$WIFI_SSID" ]; then\n'
        '            CMAKE_ARGS+=("-DWIFI_SSID=$WIFI_SSID")\n'
        "          fi\n"
        '          if [ -n "$WIFI_PASSWORD" ]; then\n'
        '            CMAKE_ARGS+=("-DWIFI_PASSWORD=$WIFI_PASSWORD")\n'
        "          fi\n"
    )
    new_cmake = (
        "        env:\n"
        "          EXTRA_CMAKE_ARGS: ${{ fromJSON(needs.prepare-matrix.outputs.config).extra_cmake_args }}\n"
        "          INJECT_WIFI_SECRETS: ${{ inputs.inject_wifi_secrets }}\n"
        "          WIFI_SSID: ${{ inputs.inject_wifi_secrets && secrets.WIFI_SSID || '' }}\n"
        "          WIFI_PASSWORD: ${{ inputs.inject_wifi_secrets && secrets.WIFI_PASSWORD || '' }}\n"
        "        run: |\n"
        "          rm -rf www/build www/dist\n"
        "          CMAKE_ARGS=(\n"
        '            -DGP2040_BOARDCONFIG="$TARGET_BOARD"\n'
        "            -DCMAKE_BUILD_TYPE=Release\n"
        '            -DPICO_SDK_PATH="$HOME/pico-sdk"\n'
        "            -DPICO_SDK_FETCH_FROM_GIT=OFF\n"
        "          )\n"
        '          if [ "$INJECT_WIFI_SECRETS" = "true" ]; then\n'
        '            if [ -n "$WIFI_SSID" ]; then\n'
        '              CMAKE_ARGS+=("-DWIFI_SSID=$WIFI_SSID")\n'
        "            fi\n"
        '            if [ -n "$WIFI_PASSWORD" ]; then\n'
        '              CMAKE_ARGS+=("-DWIFI_PASSWORD=$WIFI_PASSWORD")\n'
        "            fi\n"
        "          fi\n"
    )
    if old_cmake in txt:
        txt = txt.replace(old_cmake, new_cmake, 1)

    write_lf(path, txt, dry_run)


def patch_build_firmware(root: Path, dry_run: bool) -> None:
    path = root / ".github/workflows/build-firmware.yml"
    if not path.is_file():
        print(f"[WARN] {path.as_posix()} nicht gefunden – übersprungen")
        return
    txt = read_lf(path)

    txt = txt.replace(
        "permissions:\n  contents: write\n\njobs:\n",
        "permissions:\n  contents: read\n\njobs:\n",
        1,
    )
    if "    permissions:\n      contents: write\n    strategy:\n" not in txt:
        txt = txt.replace(
            "    if: ${{ needs.prepare.outputs.has_targets == 'true' }}\n    strategy:\n",
            "    if: ${{ needs.prepare.outputs.has_targets == 'true' }}\n    permissions:\n      contents: write\n    strategy:\n",
            1,
        )
    if 'inject_wifi_secrets = wireless == "ble+wlan"' not in txt:
        txt = txt.replace(
            '                  release_prefix = f"{cfg[\'slug\']}-{macros}macros-{wireless_slug}"\n              else:\n',
            '                  release_prefix = f"{cfg[\'slug\']}-{macros}macros-{wireless_slug}"\n                  inject_wifi_secrets = wireless == "ble+wlan"\n              else:\n',
            1,
        )
        txt = txt.replace(
            '                  release_prefix = f"{cfg[\'slug\']}-{macros}macros"\n\n              if raw_suffix:\n',
            '                  release_prefix = f"{cfg[\'slug\']}-{macros}macros"\n                  inject_wifi_secrets = False\n\n              if raw_suffix:\n',
            1,
        )
    if '"inject_wifi_secrets": inject_wifi_secrets,' not in txt:
        txt = txt.replace(
            '                  "side_swap_gpio_pin": str(max(0, cfg["side_swap_pin"])),\n              })\n',
            '                  "side_swap_gpio_pin": str(max(0, cfg["side_swap_pin"])),\n                  "inject_wifi_secrets": inject_wifi_secrets,\n              })\n',
            1,
        )
    if "secrets: inherit" in txt:
        txt = txt.replace(
            '      side_swap_oled_mode: "bottom-right"\n    secrets: inherit\n',
            '      side_swap_oled_mode: "bottom-right"\n'
            "      inject_wifi_secrets: ${{ matrix.inject_wifi_secrets }}\n"
            "    secrets:\n"
            "      WIFI_SSID: ${{ secrets.WIFI_SSID }}\n"
            "      WIFI_PASSWORD: ${{ secrets.WIFI_PASSWORD }}\n",
            1,
        )

    write_lf(path, txt, dry_run)


def patch_pico2w_workflows(root: Path, dry_run: bool) -> None:
    p1 = root / ".github/workflows/build_pico2w_16macros.yml"
    if p1.is_file():
        txt = read_lf(p1)
        if "inject_wifi_secrets:" not in txt:
            txt = txt.replace(
                "    secrets:\n      WIFI_SSID:",
                "      inject_wifi_secrets: ${{ inputs.enable_bluetooth }}\n    secrets:\n      WIFI_SSID:",
                1,
            )
        write_lf(p1, txt, dry_run)

    p2 = root / ".github/workflows/build-16macros-ble.yml"
    if p2.is_file():
        txt = read_lf(p2)
        txt = txt.replace(
            "permissions:\n  contents: write\n",
            "permissions:\n  contents: read\n",
            1,
        )
        if "    permissions:\n      contents: write\n    uses:" not in txt:
            txt = txt.replace(
                "  build-16macros-ble:\n    name: build-16macros-ble\n    uses:",
                "  build-16macros-ble:\n    name: build-16macros-ble\n    permissions:\n      contents: write\n    uses:",
                1,
            )
        if "inject_wifi_secrets:" not in txt:
            txt = txt.replace(
                "    secrets:\n      WIFI_SSID:",
                "      inject_wifi_secrets: true\n    secrets:\n      WIFI_SSID:",
                1,
            )
        write_lf(p2, txt, dry_run)


def main() -> int:
    parser = argparse.ArgumentParser(description="Wendet alle Sicherheits- und Lint-Fixes an.")
    parser.add_argument("--dry-run", action="store_true", help="Nur anzeigen, keine Dateien ändern")
    args = parser.parse_args()

    root = Path.cwd().resolve()
    if not (root / ".github/workflows").is_dir():
        print("Fehler: Bitte im Hauptverzeichnis des GP2040-CE-Repos ausführen.", file=sys.stderr)
        return 1

    print(f"Repository: {root}")
    if args.dry_run:
        print("Modus: DRY-RUN (es werden keine Dateien verändert)\n")

    # 1) Gist-Skript & Workflow angleichen + Duplikat im Root entfernen
    write_lf(root / "scripts/sync-gist.sh", SYNC_GIST_SH, args.dry_run, executable=True)
    remove_file(root / "sync-gist.sh", args.dry_run, "Duplikat von scripts/sync-gist.sh")
    write_lf(root / ".github/workflows/sync-gist.yml", SYNC_GIST_YML, args.dry_run)

    # Eventuelle .gist_id aus dem Root sicher nach .git/gist_id verschieben
    legacy_gist = root / ".gist_id"
    git_dir = root / ".git"
    if legacy_gist.is_file() and git_dir.is_dir():
        print(f"[{'DRY' if args.dry_run else 'MOVE'}] .gist_id -> .git/gist_id")
        if not args.dry_run:
            shutil.move(str(legacy_gist), str(git_dir / "gist_id"))

    # 2) Build-Workflows absichern & SC2086 beheben
    patch_build_core(root, args.dry_run)
    patch_build_firmware(root, args.dry_run)
    patch_pico2w_workflows(root, args.dry_run)

    # 3) actionlint.yml & validate-repo.yml zu 1 Workflow zusammenlegen
    write_lf(root / ".github/workflows/validate-repo.yml", VALIDATE_REPO_YML, args.dry_run)
    remove_file(
        root / ".github/workflows/actionlint.yml",
        args.dry_run,
        "in validate-repo.yml integriert (vermeidet Doppellauf)",
    )

    print("\nFertig. Prüfe das Ergebnis mit: git status && git diff --stat")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())