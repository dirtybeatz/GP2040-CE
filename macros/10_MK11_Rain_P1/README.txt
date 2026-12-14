GP2040-CE - MK11 Rain (Alle P1 Combos + Kombi A-D, 16,666 ms = 1 Frame)
======================================================================

Inhalt:
-------
- einzel_advanced/
    01 - 08  : Standard-Midscreen-BnBs (B2,1 / 2,4,2 / 1,3,3 / B3,4 -> BF4 AMP Hydro Boost oder DB1 AMP Geyser Palm -> 2,4,2,1+3 / DB1 / Fatal Blow)
    09 - 12  : Corner Optimal Loops (B2,1,D1 -> BF4 AMP -> J2 -> 2,4,2,1+3 / BF4 AMP -> J3 -> B1 -> 1,3,3 -> BF2 / DB1 AMP Corner & Fatal Blow)
    13 - 17d : Krushing Blows (F2,1+3 KB -> Fatal Blow, D2 KB, Delayed Hydroplane KB) & Brutalities (Heartless, Around The World, Edenian Rage, Just Kickin' It, Bubbling Up)
    18a - 18f: Instant Specials (Hydro Boost BF4 AMP, Geyser Palm DB1 AMP, Water Ball BF2 AMP, Argus Plunge BF3 AMP, Purple Pain DB2 AMP, Evaporate DB4)
    19a - 19d: Fatality 1 (Eye-Solated, Ueberall), Fatality 2 (Power Washer, Nah), Stage Fatality (Nah) & Friendship (Sofishticated, Mittel)
    20 - 23  : Die 4 staerksten kombinierten Super-Combos (Kombi A - D, P1)
- supercombos_p2/ -> P2-Versionen der 4 Super-Combos (Kombi A - D)
- Rain_P1_8Slot_Kombi_MacroBlock.json    -> 8-Slot Backup-Block inkl. Kombi A, B, C & D
- Rain_P1_8Slot_Standard_MacroBlock.json -> Klassischer 8-Slot Backup-Block (Hydro Boost + Geyser Palm)
- Rain_P1_6Slot_MacroBlock.json          -> Kompakter 6-Slot Backup-Block

Alle Timings sind exakte Vielfache von 16666 us (1 Frame = 16,666 ms) inkl. 2f-Neutralpuffer
und Doppel-Taps auf R1 (AMP) sowie L2+R2 (Fatal Blow).

Trigger-Belegung im 8-Slot Kombi-Block (useMacroTriggerButton: 1, macroType: 3 Hold to Repeat):
-----------------------------------------------------------------------------------------------
  Slot 1: Macro + B3 (4)   -> Rain B21 HB BnB   (B2,1 -> BF4 AMP -> B1 -> 2,4,2,1+3)
  Slot 2: Macro + B4 (8)   -> Rain 7f 133 GP    (1,3,3 -> DB1 AMP -> Back Dash -> 2,4,2,1+3)
  Slot 3: Macro + R1 (32)  -> Rain Corner HB    (Corner: B2,1,D1 -> BF4 AMP -> J2 -> 2,4,2,1+3)
  Slot 4: Macro + L1 (16)  -> Rain KombiA HBGP  (B2,1 -> BF4 AMP -> B1 -> 2,4,2 -> DB1 AMP -> B3,4)
  Slot 5: Macro + B1 (1)   -> Rain KombiB 2xHB  (1,3,3 -> BF4 AMP -> J3 -> B1 -> BF4 AMP -> J3 -> B1 -> BF2)
  Slot 6: Macro + B2 (2)   -> Rain KombiC 2xGP  (1,3,3 -> DB1 AMP -> Back Dash -> 2,4,2 -> DB1 AMP -> B3,4)
  Slot 7: Macro + R2 (128) -> Rain KombiD HBWB  (B2,1 -> BF4 AMP -> J2 -> Dash -> 2,4,2 -> BF2 AMP -> J3 -> 2,4,2,1+3)
  Slot 8: Macro + L2 (64)  -> Rain Mid MaxFB    (B2,1 -> BF4 AMP -> B1 -> 2,4,2 -> Fatal Blow)

Trigger-Belegung im 6-Slot Block (Macro + Taste):
-------------------------------------------------
  Slot 1: B3 (4)   -> Rain B21 HB BnB
  Slot 2: B4 (8)   -> Rain 7f 133 GP
  Slot 3: R1 (32)  -> Rain B34 Low HB
  Slot 4: B1 (1)   -> Rain Corner HB
  Slot 5: B2 (2)   -> Rain KombiA HBGP
  Slot 6: R2 (128) -> Rain Mid MaxFB

Feintuning-Tipps:
-----------------
- Hydro Boost (BF4 AMP) -> Air J2/J3: Da BF4 AMP Rain automatisch in die Luft katapultiert, wird
  direkt 2 bzw. 3 ohne Sprung-Richtung gedrueckt. Falls J2/J3 zu frueh oder zu spaet schlaegt,
  passe waitDuration beim zweiten R1 (366652 us = 22f) in 2-Frame-Schritten (+/-33332 us) an.
- Geyser Palm (DB1 AMP) -> Back Dash: Falls der Back Dash nach dem zweiten R1 (466648 us = 28f)
  noch nicht sauber ausloest, erhoehe diesen Wert schrittweise um +33332 us (+2 Frames).
- Variations-Hinweis: Die staerkste Meta-Kombination ist "Hydro Boost" (BF4) + "Geyser Palm" (DB1)
  (deckt Kombi A, B & C ab). Kombi D nutzt "Hydro Boost" (BF4) + "Water Ball" (BF2) fuer
  maximalen 2-Bar-Schaden.

Import-Hinweis:
---------------
- Einzelne Combo: Inhalt einer Datei aus einzel_advanced/ kopieren und im GP2040-CE Web-Configurator
  (http://192.168.7.1) unter Add-Ons Configuration -> Input Macro -> [Slot] -> Advanced einfuegen.
- Backup-Block: In der exportierten .gp2040-Datei den bestehenden "macro"-Block ersetzen und mit
  aktiviertem "Add-Ons"-Haekchen wieder importieren.
- MK11 Einstellungen: Release Check AUS, Input Window Timing LANG, Krushing Blows gehalten AUS.
