---
name: dirty-skill-dirty
description: "Entwickelt, prüft und debuggt modulare GP2040-CE-Firmware-Patches, GitHub-Actions-Build-Workflows (z. B. gp2040-modular.yml, _build-core.yml), WebConfig-/Protobuf-Änderungen und 60-FPS-Makro-JSONs unter strikter Einhaltung des 32-KB-EEPROM-Layouts."
---

# Dirty Skill – GP2040-CE Firmware & CI

Unterstützt reproduzierbare Firmware-Anpassungen für `RP2040`- und `RP2350`-Controller (z. B. `FlatboxRev4`, `Haute42 S16`, `Pico 2 W`) mit Fokus auf automatisierte Cloud-Builds, Speichersicherheit und saubere Patch-Skripte.

## Wann dieser Skill genutzt wird
- Bei Änderungen an GitHub-Actions-Workflows in `.github/workflows/` (z. B. `gp2040-modular.yml`, `_build-core.yml`).
- Bei C++-, Protobuf- oder React-Web-UI-Patches (Makro-Slots, Flash-ROM-Combo-Bänke, OLED-Anzeigen, Pin-Toggles wie P1/P2-Mirroring).
- Beim Debuggen von `static_assert`-Fehlern, `EEPROM_SIZE_BYTES`-Überschreitungen oder `lwIP`/WebConfig-Freezes (`192.168.7.1`).
- Beim Erstellen oder Prüfen von `.json`-Makrodateien im 60-FPS-Raster.
- **Nicht nutzen** für allgemeine Doku-Fragen ohne Bezug zu Build, Firmware, Web-UI oder Makros.

## Verbindliche Leitplanken
- **32-KB-EEPROM schützen:** `EEPROM_SIZE_BYTES` nicht vergrößern, um Flash-Korruption und Konsolen-Disconnects zu vermeiden. Wird Platz für zusätzliche Makro-Slots benötigt, zuerst ungenutzte Add-ons deaktivieren bzw. kürzen (z. B. `Wii`, `SNES`, `Rotary Encoder`, `USB Keyboard Host`, `Buzzer`, `Hall-Effect`, überzählige Pin-Profile).
- **Cloud-Build vor lokalem Hack:** Änderungen immer als modulare, in sich geschlossene Patch-Skripte oder per Workflow-Parameter umschaltbare Schritte für GitHub Actions (inkl. privater Draft-Releases) entwerfen.
- **Reproduzierbarkeit:** Bestehende Originaldateien minimal-invasiv patchen und Rückbau/Toggle sauber vorsehen. Keine nicht existierenden Header, Pfade oder SDK-Flags erfinden.
- **WebConfig & Puffer synchron halten:** Werden Makro-Slots oder Protobuf-Structs erweitert, immer zugehörige `lwIP`/HTTP-Puffer, Protobuf-Definitionen und React-Web-UI-Komponenten gemeinsam prüfen.
- **60-FPS-Makro-Raster:** Bei Makro-Timings exakt mit `1 Frame = 16.666 ms` rechnen. Neutrale Puffer, Haltezeiten und bei Bedarf Double-Taps einplanen, damit Online-Rollback keine Eingaben verschluckt.

## Vorgehen
1. **Kontext prüfen:** Relevante Dateien im Repo lesen (`CMakeLists.txt`, Board-Config unter `configs/`, Workflows in `.github/workflows/`, betroffene Dateien in `src/`, `headers/`, `proto/`, `www/`).
2. **Speicher- & Puffer-Impact bewerten:** Prüfen, ob Struct-Größen `EEPROM_SIZE_BYTES` sprengen, `static_assert`-Checks auslösen oder WebConfig-Payloads (`192.168.7.1`) überlaufen lassen.
3. **Modularen Patch liefern:** Änderungen kompakt, kopierfertig und idealerweise als deterministischen Patch oder Workflow-Step ausgeben. Riskante Stellen kurz begründen.
4. **Verifikation benennen:** Konkrete Prüfungen für den nächsten Build-Lauf angeben (Workflow-Dispatch, Compiler-Assertions, Flash-Test, WebConfig-Aufruf oder Makro-Import).

## Layer-Übersicht

| Bereich | Typische Pfade | Worauf zu achten ist |
| :--- | :--- | :--- |
| **CI / Cloud-Build** | `.github/workflows/` | Parameter sauber durchreichen, idempotente Patch-Skripte, Artefakte/Draft-Release |
| **Firmware (C++)** | `src/`, `headers/`, `configs/` | `static_assert`, Board-Defines (`FlatboxRev4`, `RP2040`/`RP2350`), Pin-Konflikte |
| **EEPROM / Protobuf** | `proto/`, Storage-Header | Strikt innerhalb von 32 KB (`EEPROM_SIZE_BYTES`), Abwärtskompatibilität |
| **WebConfig / UI** | `www/`, Server-Handler | Puffergrößen (`lwIP`), JSON-/Protobuf-Limits bei 8–10 Makro-Slots |
| **Makros (JSON)** | Makro-Dateien / Editor | Exaktes 60-FPS-Raster (`16.666 ms`), P1-Ausrichtung, Neutral-Frames |

## Beispiel-Ausgabe
```markdown
### Ergebnis
- **Status:** OK / Risiko / Blocker
- **Betroffene Layer:** z. B. CI-Workflow, Protobuf, Firmware
- **EEPROM- & Puffer-Check:** Kurze Einschätzung zu 32-KB-Limit und WebConfig-Puffern
- **Befund:** Konkrete Ursache mit Dateipfad und Zeile/Symbol
- **Patch:** Minimal-invasiver Fix oder Workflow-Anpassung
- **Test:** Wie der Fix im nächsten Actions-Build bzw. auf dem Controller verifiziert wird
```
