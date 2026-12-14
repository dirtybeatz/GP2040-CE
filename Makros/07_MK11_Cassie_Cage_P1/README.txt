GP2040-CE - MK11 Cassie Cage (Alle P1 Combos + Kombi A-D, 16,666 ms = 1 Frame)
=============================================================================

Inhalt:
-------
- einzel_advanced/
    01 - 08  : Standard-Midscreen-BnBs (F4,1 / B2,4 / 1,1,1 / F3,4 -> DB1 AMP Kneecappin' -> BD3 / BF4 / Fatal Blow + Yaas Queen BF2 AMP & Dual Wielding BF1 AMP)
    09 - 12  : Corner Optimal Loops (DB1 AMP -> J3 / 3,4 -> 1,1,1 -> BF4 / BD3 AMP / Fatal Blow)
    13 - 17d : Krushing Blows (B1,3 Hot Take KB, B2,4,3 KB, D2 KB) & 5 Brutalities (Got Yo Ass Beat, Damn I'm Good, Holy Moly, Make It Pop, Boom Bitch)
    18a - 18f: 6 Instant Specials (Kneecappin' DB1 AMP, Ball Buster BD3 AMP, Shoulder Charge BF2 AMP, Flying Glow Kick BF3, Bubble/Burst DB4, Up Glow Kick BF4 AMP)
    19a - 19d: Fatality 1 (I <3 U, Mittel), Fatality 2 (#GirlPower, Weit), Stage Fatality (Nah) & Friendship (Feeling Cute, Mittel)
    20 - 23  : Die 4 staerksten kombinierten Super-Combos (Kombi A - D, P1)
- supercombos_p2/ -> P2-Versionen der 4 Super-Combos (Kombi A - D)
- CassieCage_P1_8Slot_Kombi_MacroBlock.json    -> 8-Slot Backup-Block inkl. Kombi A, B, C & D
- CassieCage_P1_8Slot_Standard_MacroBlock.json -> Klassischer 8-Slot Backup-Block (Standard)
- CassieCage_P1_6Slot_MacroBlock.json          -> Kompakter 6-Slot Backup-Block

Alle Timings sind exakte Vielfache von 16666 us (1 Frame = 16,666 ms) inkl. 2f-Neutralpuffer
und Doppel-Taps auf R1 (AMP) sowie L2+R2 (Fatal Blow).

Trigger-Belegung im 8-Slot Kombi-Block (useMacroTriggerButton: 1, macroType: 3 Hold to Repeat):
-----------------------------------------------------------------------------------------------
  Slot 1: Macro + B3 (4)   -> CC F41 1Bar BnB   (F4,1 -> DB1 AMP -> Dash -> 1,1,1 -> BD3 Restand)
  Slot 2: Macro + B4 (8)   -> CC B24 1Bar BnB   (B2,4 -> DB1 AMP -> Dash -> 1,1,1 -> BF4)
  Slot 3: Macro + R1 (32)  -> CC F34 Low BnB    (F3,4 -> DB1 AMP -> Dash -> 1,1,1 -> BD3)
  Slot 4: Macro + L1 (16)  -> CC KombiA 2KB     (B1,3 KB -> 4 -> DB1 AMP -> Dash -> 1,1,1 -> BD3 AMP [3. Ball Buster KB!])
  Slot 5: Macro + B1 (1)   -> CC KombiB 2Bar    (F4,1 -> DB1 AMP -> Dash -> 4 -> 1,1,1 -> BF2 AMP Shoulder Charge)
  Slot 6: Macro + B2 (2)   -> CC KombiC KB+FB   (B1,3 KB -> 4 -> DB1 AMP -> Dash -> 1,1,1 -> Fatal Blow)
  Slot 7: Macro + R2 (128) -> CC KombiD Crnr2B  (Corner: B2,4 -> DB1 AMP -> J3 -> 1,1,1 -> BF4 AMP)
  Slot 8: Macro + L2 (64)  -> CC D2 KB Follow   (nach D2 KB: Dash -> 4 -> DB1 AMP -> Dash -> 1,1,1 -> BD3 AMP)

Trigger-Belegung im 6-Slot Block (Macro + Taste):
-------------------------------------------------
  Slot 1: B3 (4)   -> CC F41 1Bar BnB
  Slot 2: B4 (8)   -> CC B24 1Bar BnB
  Slot 3: R1 (32)  -> CC F34 Low BnB
  Slot 4: B1 (1)   -> CC Corner J3 BnB
  Slot 5: B2 (2)   -> CC KombiA 2KB
  Slot 6: R2 (128) -> CC Mid MaxFB P1

Feintuning-Tipps:
-----------------
- Kneecappin' (DB1 AMP) -> Dash: Falls Cassie nach dem zweiten R1 (499980 us = 30f) noch nicht
  losdasht, erhoehe diesen waitDuration-Wert um +33332 us (+2 Frames).
- Corner J3 nach DB1 AMP: Falls J3 unter dem Gegner durchgeht, verkuerze den Wait nach Jump-Fwd
  (233324 us = 14f) um -33332 us (-2 Frames).
- Variations-Hinweis: Routen mit DB1 benoetigen "Kneecappin'" (Digital Soldier / Custom); Kombi B
  und Slot 06/16 benoetigen zusaetzlich "Shoulder Charge" (BF2).

Import-Hinweis:
---------------
- Einzelne Combo: Inhalt einer Datei aus einzel_advanced/ kopieren und im GP2040-CE Web-Configurator
  (http://192.168.7.1) unter Add-Ons Configuration -> Input Macro -> [Slot] -> Advanced einfuegen.
- Backup-Block: In der exportierten .gp2040-Datei den bestehenden "macro"-Block ersetzen und mit
  aktiviertem "Add-Ons"-Haekchen wieder importieren.
- MK11 Einstellungen: Release Check AUS, Input Window Timing LANG, Krushing Blows gehalten AUS.
