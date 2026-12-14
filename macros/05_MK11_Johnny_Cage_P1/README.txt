GP2040-CE - MK11 Johnny Cage (Alle P1 Combos + Kombi A-D, 16,666 ms = 1 Frame)
=============================================================================

Inhalt:
-------
- einzel_advanced/
    01 - 07  : Alle Standard-Midscreen-BnBs (F3,4,4 / 2,4,4 / B3,4 / 1,2 / 3,4 -> Nut Punch BD3 AMP -> Shadow Kick BF4 / Rising Star DB3 AMP) & Midscreen Fatal Blow
    08 - 11  : Optimale Variations-Routen mit Pissed Off (DBF1) & 0-Bar Unbreakable Armor-Breaker (1,2,1 -> DBF1)
    12 - 15  : Corner S2-Loops (Shadow Kick / Pissed Off), 2-Bar Forceball-Extender & Corner Fatal Blow
    16 - 18e : Throwing Shades DD2 KB Follow-up, D2 KB Follow-up & 5 Brutalities (Come Again, Caged Rage, Bloody Funny, Say Uncle, Fall Guy)
    19a - 19f: 6 Instant Specials (Nut Punch BD3 AMP, Shadow Kick BF4, Pissed Off DBF1, Throwing Shades DD2, Mime Time Parry DB1, Rising Star DB3 AMP)
    20a - 20d: Fatality 1 (Mr. Cage's Neighborhood, Nah), Fatality 2 (Who Hired This Guy, Nah), Stage Fatality (Nah) & Friendship (Dub Dub WB, Mittel)
    21 - 24  : Die 4 staerksten kombinierten Super-Combos (Kombi A - D, P1 inkl. Fatal-Blow-Cancel!)
- supercombos_p2/ -> P2-Versionen der 4 Super-Combos (Kombi A - D)
- JohnnyCage_P1_8Slot_Kombi_MacroBlock.json         -> 8-Slot Backup-Block inkl. Kombi A, B, C & D
- JohnnyCage_P1_8Slot_Standard_MacroBlock.json      -> Klassischer 8-Slot Backup-Block (alle Variationen, ohne Pissed Off)
- JohnnyCage_P1_8Slot_Pro_MacroBlock.json           -> 8-Slot Pro-Block (mit Pissed Off DBF1 & Shades KB)
- JohnnyCage_P1_6Slot_MacroBlock.json               -> Kompakter 6-Slot Backup-Block
- JohnnyCage_4SuperCombos_P1_4Slot_MacroBlock.json  -> 4-Slot Block nur fuer Kombi A - D (P1)
- JohnnyCage_4SuperCombos_P1_P2_8Slot_MacroBlock.json -> 8-Slot Block fuer Kombi A - D auf P1 (Slots 1-4) & P2 (Slots 5-8)

Alle Timings sind exakte Vielfache von 16666 us (1 Frame = 16,666 ms) inkl. 2f-Neutralpuffer
und Doppel-Taps auf R1 (AMP) sowie L2+R2 (Fatal Blow).

Trigger-Belegung im 8-Slot Kombi-Block (useMacroTriggerButton: 1, macroType: 3 Hold to Repeat):
-----------------------------------------------------------------------------------------------
  Slot 1: Macro + B3 (4)   -> JC F344 1Bar BnB  (F3,4,4 -> BD3 AMP -> Dash -> 1,2,1 -> BF4)
  Slot 2: Macro + B4 (8)   -> JC Low B34 BnB    (B3,4 -> BD3 AMP -> Dash -> 1,2,1 -> BF4)
  Slot 3: Macro + R1 (32)  -> JC 7f 12 Punish   (1,2 -> BD3 AMP -> Dash -> 1,2,1 -> BF4)
  Slot 4: Macro + L1 (16)  -> JC KombiA FBC+KB  (F3,4,4 -> FB Dash-Cancel -> DD2 Shades KB -> Dash -> 3,4 -> BD3 AMP -> Dash -> 1,2,1 -> DBF1)
  Slot 5: Macro + B1 (1)   -> JC KombiB FBC Uni (Universal: F3,4,4 -> FB Dash-Cancel -> 3,4 -> BD3 AMP -> Dash -> 1,2,1 -> DB3 AMP)
  Slot 6: Macro + B2 (2)   -> JC KombiC Crnr 2B (Corner 2-Bar: 3,4 -> BD3 AMP -> 3,4 -> Low Forceball AMP -> 1,2,1 -> DBF1)
  Slot 7: Macro + R2 (128) -> JC KombiD CashOut (Midscreen 2-Bar Cashout: F3,4,4 -> BD3 AMP -> Dash -> B2 -> F4 -> DBF1 AMP)
  Slot 8: Macro + L2 (64)  -> JC Mid MaxFB P1   (F3,4,4 -> BD3 AMP -> Dash -> 1,2,1 -> Fatal Blow)

Trigger-Belegung im 6-Slot Block (Macro + Taste):
-------------------------------------------------
  Slot 1: B3 (4)   -> JC F344 1Bar BnB
  Slot 2: B4 (8)   -> JC 244 1Bar BnB
  Slot 3: R1 (32)  -> JC Low B34 BnB
  Slot 4: B1 (1)   -> JC 7f 12 Punish
  Slot 5: B2 (2)   -> JC Corner S2Loop
  Slot 6: R2 (128) -> JC Mid MaxFB P1

Feintuning-Tipps:
-----------------
- Nut Punch (BD3 AMP) -> Dash: Falls Johnny nach dem zweiten R1 (533312 us = 32f) noch nicht
  losdasht, erhoehe diesen waitDuration-Wert schrittweise um +33332 us (+2 Frames).
- Falls 1,2,1 oder B2 nach dem Dash unter dem Gegner durchgeht, verkuerze den Wait nach dem
  zweiten Dash-F (83330 us = 5f) auf 49998 us (3f).
- Fatal Blow Dash-Cancel (Kombi A & B): Funktioniert nur unter 30% HP mit verfuegbarem Fatal Blow!
  Der Makro haelt L2+R2 kurz (6f) und bricht direkt mit Forward-Dash ab.

Import-Hinweis:
---------------
- Einzelne Combo: Inhalt einer Datei aus einzel_advanced/ kopieren und im GP2040-CE Web-Configurator
  (http://192.168.7.1) unter Add-Ons Configuration -> Input Macro -> [Slot] -> Advanced einfuegen.
- Backup-Block: In der exportierten .gp2040-Datei den bestehenden "macro"-Block ersetzen und mit
  aktiviertem "Add-Ons"-Haekchen wieder importieren.
- MK11 Einstellungen: Release Check AUS, Input Window Timing LANG, Krushing Blows gehalten AUS.
