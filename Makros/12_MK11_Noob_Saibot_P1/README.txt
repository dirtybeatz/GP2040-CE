GP2040-CE - MK11 Noob Saibot (Alle P1 Combos + Kombi A-D, 16,666 ms = 1 Frame)
=============================================================================

Inhalt:
-------
- einzel_advanced/
    01 - 08  : Standard-Midscreen-BnBs (1,1,3 / B1,1+3 / F2,2,1 / 2,1,2 / B3 -> Shadow Portals DU AMP oder Sickle Snag DB1 AMP -> BF3 Slide / BF2 Tackle / 2-Bar & Fatal Blow)
    09 - 12  : Corner Optimal Loops (1,1,3 -> DU AMP -> J2 -> F2,2,1 -> BF3, F2,2,1 -> DB1 AMP -> 4 -> 1,1,3 -> DB1, 0-Bar 2,1,2 -> 4 -> DB4 Loop & Corner Fatal Blow)
    13 - 17d : Krushing Blows (B1,1+3,2 Counter/Punish KB, D2 KB Follow-up), Dark Sabbath 0-Bar DB4 & 5 Brutalities (Wow Out, More Portals More Problems, Running Man, Good To Be Back, The Darkness)
    18a - 18f: Instant Specials (Shadow Portals DU AMP, Sickle Snag DB1 AMP, Shadow Slide BF3 AMP, Shadow Tackle BF2 AMP, Rising Shadow Kick DB4, Spirit Ball / Ghostball BF1)
    19a - 19d: Fatality 1 (Split Decision, Mittel), Fatality 2 (Double Trouble, Nah), Stage Fatality (Nah) & Friendship (Me And My Shadow, Mittel)
    20 - 23  : Die 4 staerksten kombinierten Super-Combos (Kombi A - D, P1)
- supercombos_p2/ -> P2-Versionen der 4 Super-Combos (Kombi A - D)
- NoobSaibot_P1_8Slot_Kombi_MacroBlock.json    -> 8-Slot Backup-Block inkl. Kombi A, B, C & D
- NoobSaibot_P1_8Slot_Standard_MacroBlock.json -> Klassischer 8-Slot Backup-Block (Shadow Portals + Sickle Snag)
- NoobSaibot_P1_6Slot_MacroBlock.json          -> Kompakter 6-Slot Backup-Block

Alle Timings sind exakte Vielfache von 16666 us (1 Frame = 16,666 ms) inkl. 2f-Neutralpuffer
und Doppel-Taps auf R1 (AMP) sowie L2+R2 (Fatal Blow).

Trigger-Belegung im 8-Slot Kombi-Block (useMacroTriggerButton: 1, macroType: 3 Hold to Repeat):
-----------------------------------------------------------------------------------------------
  Slot 1: Macro + B3 (4)   -> Noob 113 BnB P1   (1,1,3 -> DU AMP -> Dash -> F2,2,1 -> BF3)
  Slot 2: Macro + B4 (8)   -> Noob B113 Mid P1  (B1,1+3 -> DU AMP -> Dash -> 1,1,3 -> BF2)
  Slot 3: Macro + R1 (32)  -> Noob F221 Snag    (F2,2,1 -> DB1 AMP -> Late J2 -> 1,1,3 -> BF3)
  Slot 4: Macro + L1 (16)  -> Noob KombiA 2B    (2-Bar Meta: F2,2,1 -> DB1 AMP -> J2 -> B1,1+3 -> DU AMP -> Dash -> 1,1,3 -> DB1)
  Slot 5: Macro + B1 (1)   -> Noob KombiB 2B    (2-Bar Punish: 1,1,3 -> DU AMP -> J2 -> F2,2,1 -> DB1 AMP -> 1,1,3 -> BF3)
  Slot 6: Macro + B2 (2)   -> Noob KombiC 1B+FB (Comeback: 2,1,2 -> 4 -> DB4 -> B1,1+3 -> DU AMP -> Dash -> 1,1,3 -> Fatal Blow)
  Slot 7: Macro + R2 (128) -> Noob KombiD Crnr2 (Corner 2-Bar: F2,2,1 -> DB4 -> B1,1+3 -> DU AMP -> Dash -> 1,1,3 -> DB1 AMP -> 1,1,3 -> DB1)
  Slot 8: Macro + L2 (64)  -> Noob Mid MaxFB    (B1,1+3 -> DU AMP -> Dash -> 1,1,3 -> Fatal Blow)

Trigger-Belegung im 6-Slot Block (Macro + Taste):
-------------------------------------------------
  Slot 1: B3 (4)   -> Noob 113 BnB P1
  Slot 2: B4 (8)   -> Noob B113 Mid P1
  Slot 3: R1 (32)  -> Noob F221 Snag
  Slot 4: B1 (1)   -> Noob Corner 1B
  Slot 5: B2 (2)   -> Noob KombiA 2B
  Slot 6: R2 (128) -> Noob Mid MaxFB

Feintuning-Tipps:
-----------------
- Shadow Portals (DU AMP) -> Dash -> Follow-up: Falls der Vorwaerts-Dash nach dem Portal-Drop
  etwas zu frueh ansetzt, passe waitDuration beim zweiten R1 (566644 us = 34f) in
  2-Frame-Schritten (+/-33332 us) an.
- Sickle Snag (DB1 AMP) -> Late J2: Der Sprung nach DB1 AMP muss leicht verzoegert treffen,
  damit B1,1+3 bzw. 1,1,3 sauber landet (waitDuration beim zweiten R1 = 499980 us = 30f).
- Variations-Hinweis: Die staerkste Meta-Kustom-Kombination fuer Noob Saibot ist
  "Shadow Portals" (DU AMP) + "Sickle Snag" (DB1) + "Shadow Slide" (BF3) — deckt fast alle
  Dateien inkl. Kombi A & B ab. Fuer Kombi C, D & Datei 11/15 bleibt "Rising Shadow Kick" (DB4)
  als Standard-Move aktiv.

Import-Hinweis:
---------------
- Einzelne Combo: Inhalt einer Datei aus einzel_advanced/ kopieren und im GP2040-CE Web-Configurator
  (http://192.168.7.1) unter Add-Ons Configuration -> Input Macro -> [Slot] -> Advanced einfuegen.
- Backup-Block: In der exportierten .gp2040-Datei den bestehenden "macro"-Block ersetzen und mit
  aktiviertem "Add-Ons"-Haekchen wieder importieren.
- MK11 Einstellungen: Release Check AUS, Input Window Timing LANG, Krushing Blows gehalten AUS.
