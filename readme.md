# GP2040-CE Macros Offline — Bibliothek & Editor

Eine **100 % eigenständige Offline-Webanwendung** (Single-File HTML ohne externe Abhängigkeiten) zum Verwalten, Bearbeiten, Simulieren und Exportieren von **GP2040-CE Makros** und Combo-Paketen – optimiert für Fighting Games wie *Mortal Kombat 11 (MK11)* und *Dragon Ball FighterZ (DBFZ)*.

🔗 **Live-Demo (GitHub Pages):** `https://<dein-benutzername>.github.io/<repo-name>/`

---

## Features

### 1. Combo-Bibliothek (ZIP & JSON Import)
* **Offline-ZIP-Entpacker:** Ziehe komplette `.zip`-Archive (inkl. Unterordner, Store & Deflate) oder einzelne `.json`-Dateien per Drag & Drop in den Browser.
* **Automatische Erkennung:** Ordnet importierte Dateien automatisch dem passenden Spiel (**MK11**, **DBFZ**, **Sonstige**) und Charakter zu.
* **Filter & Suche:** Durchsuche deine Bibliothek nach Dateinamen, Charakteren oder Makro-Labels.
* **Backup & Export:** Sichere die gesamte Bibliothek als JSON oder exportiere einzelne Loadouts direkt für GP2040-CE.

### 2. Offline Macro Editor
* **Volle GP2040-CE-Kompatibilität:** Bearbeite `macroPin`, `macroLabel`, Trigger-Modi (*Press*, *Hold Repeat*, *Toggle*), `Interruptible`, `Exclusive`, `Show Frames` und `Uses Button`.
* **Flexibles Button-Layout:** Umschaltbare Anzeige zwischen **GP2040**, **PS4**, **XInput** und **Arcade**.
* **60-FPS-Präzision:** Ein-Klick-Rundung aller Eingaben auf exakte 60-FPS-Frames (`16.666 ms` / `16666 µs`).
* **Timeline-Vorschau:** Live-Simulation der Makro-Abfolge inklusive Frame-Zähler und Anzeige der aktiven Inputs.
* **Advanced Editor:** Direkter Import/Export über JSON-Arrays oder Kompakt-Notation (z. B. `2f|Down+Right+B3|1f`).

### 3. Dokumentation & Referenz (DE / EN)
* Integrierte zweisprachige Dokumentation (Deutsch / Englisch) mit Volltextsuche.
* Vollständige **Bitmask-Referenztabelle** für alle 18 GP2040-CE Gamepad-Inputs.
* Eingebauter **60-FPS-Umrechner** (Frames ↔ Millisekunden ↔ Mikrosekunden).

### 4. Selbst-Export (Portable HTML)
* Über **„Offline-HTML inkl. Bibliothek speichern (.html)“** kannst du den gesamten aktuellen Stand (inkl. deiner importierten Combo-Bibliothek und Editor-Einstellungen) in eine einzige portable HTML-Datei exportieren.

---

## Nutzung & Deployment

### Lokal nutzen
Einfach die `index.html` herunterladen und per Doppelklick in einem modernen Browser (Chrome, Edge, Firefox, Safari) öffnen – es wird kein Webserver und keine Internetverbindung benötigt.

### Über GitHub Pages hosten
1. Stelle sicher, dass die Hauptdatei im Repository `index.html` heißt.
2. Gehe im Repository auf **Settings → Pages**.
3. Wähle unter **Source** die Option **Deploy from a branch** sowie deinen Branch (z. B. `main`) und den Ordner (`/(root)` oder `/docs`).
4. Speichere die Einstellungen – nach wenigen Minuten ist die Anwendung online erreichbar.

> **Tipp:** Wenn du vorinstallierte Combos für alle Besucher bereitstellen möchtest, importiere deine `.zip`/`.json`-Dateien lokal, klicke auf **„Offline-HTML inkl. Bibliothek speichern (.html)“**, benenne die gespeicherte Datei in `index.html` um und pushe sie ins Repository.

---

## Lizenz

Dieses Projekt steht zur freien privaten und Community-Nutzung zur Verfügung. GP2040-CE ist ein eigenständiges Open-Source-Firmware-Projekt.