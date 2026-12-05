---
name: dirty-skill-dirty
description: Kurze Beschreibung, WAS dieser Skill tut und WANN Copilot ihn nutzen soll.
---

# Dirty Skill

Kurzer Überblick (1–2 Sätze) über das Ziel dieses Skills.

## Wann dieser Skill genutzt wird
- Wenn der Nutzer nach [Aufgabe A] fragt.
- Wenn Dateien im Verzeichnis `[pfad/]` erstellt oder geändert werden.
- **Nicht nutzen**, wenn [Ausnahme].

## Vorgehen
1. **Kontext prüfen:** Lies relevante Dateien im Repository.
2. **Analyse durchführen:** Prüfe den Code anhand der Regeln unter *Qualitätskriterien*.
3. **Hilfsskript ausführen (optional):** Falls nötig, nutze `scripts/check.sh` zur Verifizierung.
4. **Ergebnis liefern:** Fasse Befunde kompakt zusammen und liefere konkrete Änderungsvorschläge.

## Qualitätskriterien & Regeln
- Halte dich strikt an bestehende Projekt-Konventionen.
- Erfinde keine nicht existierenden Abhängigkeiten oder Pfade.
- Dokumentiere Änderungen knapp und begründe riskante Anpassungen.

## Referenzen
- Detaillierte Vorgaben liegen in `references/guidelines.md`.

## Beispiel-Ausgabe
```markdown
### Ergebnis
- **Status:** OK / Handlungsbedarf
- **Befund:** Kurze Beschreibung des Problems
- **Vorschlag:** Konkreter Fix
```
