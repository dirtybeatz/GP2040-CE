GP2040-CE - MK11 Kabal (Alle P1 Combos + Kombi A-D, 16,666 ms = 1 Frame)
=======================================================================

Inhalt:
-------
- einzel_advanced/
    01 - 08  : Standard-Midscreen-BnBs (B1,2 / F2,2 / 1,1,1 / F4 / 2,2 -> Nomad Dash BF3 -> S4 Hook Slam DB4 / Extended Hook DB3 / Hook Grab DB2 AMP / Slight Gas Air BF3 & Midscreen Fatal Blow)
    09 - 12  : Corner Optimal Loops (0-Bar B1,2 -> BF3 -> J2 -> 2,3 -> 2,3 -> DB4, Hook Grab Loop, Slight Gas Air-Drop & Corner Fatal Blow)
    13 - 17d : Krushing Blows (B1,2,D2 Counter/Punish KB, D2 KB Follow-up), Low 50/50 Mixup (F2,2 -> BF2) & 5 Brutalities (Hard To Breathe, Nowhere To Run, Heart Attack, Spin Me Right Round, Spinner Winner)
    18a - 18f: Instant Specials (Nomad Dash BF3, Hook Grab DB2 AMP, Hook Slam DB4 AMP, Low Hook Grab BF2, Rolling Buzzsaw DB1 AMP, Extended Hook DB3)
    19a - 19d: Fatality 1 (Road Rash, Mittel), Fatality 2 (Hooked, Nah), Stage Fatality (Nah) & Friendship (Bop It, Mittel)
    20 - 23  : Die 4 staerksten kombinierten Super-Combos (Kombi A - D, P1)
- supercombos_p2/ -> P2-Versionen der 4 Super-Combos (Kombi A - D)
- Kabal_P1_8Slot_Kombi_MacroBlock.json    -> 8-Slot Backup-Block inkl. Kombi A, B, C & D
- Kabal_P1_8Slot_Standard_MacroBlock.json -> Klassischer 8-Slot Backup-Block (Slight Gas + Hook Grab)
- Kabal_P1_6Slot_MacroBlock.json          -> Kompakter 6-Slot Backup-Block

Alle Timings sind exakte Vielfache von 16666 us (1 Frame = 16,666 ms) inkl. 2f-Neutralpuffer
und Doppel-Taps auf R1 (AMP) sowie L2+R2 (Fatal Blow).

Trigger-Belegung im 8-Slot Kombi-Block (useMacroTriggerButton: 1, macroType: 3 Hold to Repeat):
-----------------------------------------------------------------------------------------------
  Slot 1: Macro + B3 (4)   -> Kab B12 0Bar P1   (0-Bar Universal: B1,2 -> BF3 -> Dash -> 4 -> DB4 Hook Slam)
  Slot 2: Macro + B4 (8)   -> Kab F22 Gas 1B    (Meta Slight Gas: F2,2 -> BF3 -> Dash -> 2,3 -> DB2 AMP -> J2 -> Air BF3 -> 2,3 -> DB4)
  Slot 3: Macro + R1 (32)  -> Kab Corner Gas    (Corner Meta: B1,2 -> BF3 -> 2,3 -> DB2 AMP -> J3 -> Air BF3 -> 2,3 -> DB4)
  Slot 4: Macro + L1 (16)  -> Kab KombiA KB1B   (B1,2,D2 KB: B1,2,D2 KB -> 2,3 -> DB2 AMP -> J2 -> Air BF3 -> 2,3 -> BF3 -> Dash -> 4 -> DB4)
  Slot 5: Macro + B1 (1)   -> Kab KombiB 2Bar   (2-Bar Max: B1,2 -> BF3 -> Dash -> 2,3 -> DB2 AMP -> J2 -> Air BF3 -> 2,3 -> DB2 AMP -> 4 -> DB4)
  Slot 6: Macro + B2 (2)   -> Kab KombiC CrnrKB (Corner B1,2,D2 KB: B1,2,D2 KB -> 2,3 -> BF3 -> 4 -> DB2 AMP -> J3 -> Air BF3 -> 2,3 -> DB4)
  Slot 7: Macro + R2 (128) -> Kab KombiD KB+FB  (KB + Fatal Blow: B1,2,D2 KB -> 2,3 -> BF3 -> Dash -> 4 -> DB2 AMP -> J2 -> Air BF3 -> 4 -> FB)
  Slot 8: Macro + L2 (64)  -> Kab Mid MaxFB     (1-Bar + FB: B1,2 -> BF3 -> Dash -> 4 -> DB2 AMP -> 4 -> Fatal Blow)

Trigger-Belegung im 6-Slot Block (Macro + Taste):
-------------------------------------------------
  Slot 1: B3 (4)   -> Kab B12 0Bar P1
  Slot 2: B4 (8)   -> Kab 7f 111 0Bar
  Slot 3: R1 (32)  -> Kab F22 Gas 1B
  Slot 4: B1 (1)   -> Kab Corner Gas
  Slot 5: B2 (2)   -> Kab KombiA KB1B
  Slot 6: R2 (128) -> Kab Mid MaxFB

Feintuning-Tipps:
-----------------
- Slight Gas (J2/J3 -> Air BF3 -> 2,3): Nach dem Air-Slight-Gas-Drop landet Kabal extrem schnell.
  Falls 2,3 noch in der Luft verschluckt wird, erhoehe waitDuration bei Air BF3 (266656 us = 16f)
  um +33332 us (+2 Frames).
- Hook Grab (DB2 AMP) -> J2/J3: Falls der Jump-In nach DB2 AMP etwas zu frueh ansetzt, passe
  waitDuration beim zweiten R1 (399984 us = 24f) in 2-Frame-Schritten (+/-33332 us) an.
- Variations-Hinweis: Die staerkste MK11-Pro-Kustom-Kombination fuer Kabal ist
  "(Air) Slight Gas" (2 Slots, Air BF3) + "Hook Grab" (1 Slot, DB2) — damit laufen 01 - 03,
  05 - 14 sowie alle 4 Super-Combos (Kombi A - D) ohne Umbau!

Import-Hinweis:
---------------
- Einzelne Combo: Inhalt einer Datei aus einzel_advanced/ kopieren und im GP2040-CE Web-Configurator
  (http://192.168.7.1) unter Add-Ons Configuration -> Input Macro -> [Slot] -> Advanced einfuegen.
- Backup-Block: In der exportierten .gp2040-Datei den bestehenden "macro"-Block ersetzen und mit
  aktiviertem "Add-Ons"-Haekchen wieder importieren.
- MK11 Einstellungen: Release Check AUS, Input Window Timing LANG, Krushing Blows gehalten AUS.
