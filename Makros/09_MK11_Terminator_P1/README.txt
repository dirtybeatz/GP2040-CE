GP2040-CE - MK11 Terminator T-800 (Alle P1 Combos + Kombi A-D, 16,666 ms = 1 Frame)
==================================================================================

Inhalt:
-------
- einzel_advanced/
    01 - 08  : Standard-Midscreen-BnBs (F3,2 -> B2 -> Dash -> 1,2,1 -> DBF2 / DBF2 AMP / BF1 / Fatal Blow + Low B3,1 & Infiltrator Toss)
    09 - 12b : Corner Optimal Loops (Running Man Kick BF4,3 meterless Launcher, Infiltrator Toss DB2 AMP, Death Grip & Corner Fatal Blow [0-Bar RM & 1-Bar DB2])
    13 - 17c : Krushing Blows (F3,4 KB, D2 KB) & 5 Brutalities (Marked For Termination, No Bargaining, Target Acquired, Hunter Killer, Final War)
    18a - 18f: 6 Instant Specials (Albi Back Breaker / Gorilla Press DBF2, Infiltrator Toss DB2 AMP, T.D.E. DB3 AMP, Terminate DB3, Endo Lunge BF4 AMP, Sawed Off BF1 AMP)
    19a - 19d: Fatality 1 (I'm Back, Nah), Fatality 2 (Target Terminated, Mittel), Stage Fatality (Nah) & Friendship (Stuntman, Mittel)
    20 - 23  : Die 4 staerksten kombinierten Super-Combos (Kombi A - D, P1)
- supercombos_p2/ -> P2-Versionen der 4 Super-Combos (Kombi A - D)
- Terminator_P1_8Slot_Kombi_MacroBlock.json    -> 8-Slot Backup-Block inkl. Kombi A, B, C & D
- Terminator_P1_8Slot_Standard_MacroBlock.json -> Klassischer 8-Slot Backup-Block (Dark Fate / Running Man)
- Terminator_P1_6Slot_MacroBlock.json          -> Kompakter 6-Slot Backup-Block

Alle Timings sind exakte Vielfache von 16666 us (1 Frame = 16,666 ms) inkl. 2f-Neutralpuffer
und Doppel-Taps auf R1 (AMP) sowie L2+R2 (Fatal Blow).

Trigger-Belegung im 8-Slot Kombi-Block (useMacroTriggerButton: 1, macroType: 3 Hold to Repeat):
-----------------------------------------------------------------------------------------------
  Slot 1: Macro + B3 (4)   -> T800 F32 0Bar BnB  (F3,2 -> B2 -> Dash -> 1,2,1 -> DBF2)
  Slot 2: Macro + B4 (8)   -> T800 B31 Low RM    (B3,1 -> Running Man Tackle AMP)
  Slot 3: Macro + R1 (32)  -> T800 Crnr 0B RM    (Corner: F3,2 -> 4 -> BF4,3 -> B2 -> 1,2,1 -> DBF2)
  Slot 4: Macro + L1 (16)  -> T800 KombiA 2KB    (F3,4 KB -> 4 -> DB2 AMP -> Dash -> 1,2,1 -> DBF2 AMP Albi KB!)
  Slot 5: Macro + B1 (1)   -> T800 KombiB Crnr   (Corner: F3,2 -> 4 -> BF4,3 -> 4 -> DB2 AMP -> 1,2,1 -> DBF2)
  Slot 6: Macro + B2 (2)   -> T800 KombiC KBFB   (F3,4 KB -> 4 -> DB2 AMP -> Dash -> 1,2,1 -> Fatal Blow)
  Slot 7: Macro + R2 (128) -> T800 KombiD OH     (Vice Grip + Incapacitator: F2,1+3 AMP -> Dash -> B2 -> Dash -> 1,2,1 -> DBF2 AMP)
  Slot 8: Macro + L2 (64)  -> T800 D2 KB Opt     (nach D2 KB: B2 -> Dash -> 1,2,1 -> DBF2 AMP)

Trigger-Belegung im 6-Slot Block (Macro + Taste):
-------------------------------------------------
  Slot 1: B3 (4)   -> T800 F32 0Bar BnB
  Slot 2: B4 (8)   -> T800 F32 1Bar AMP
  Slot 3: R1 (32)  -> T800 B31 Low RM
  Slot 4: B1 (1)   -> T800 Crnr 0B RM
  Slot 5: B2 (2)   -> T800 KombiA 2KB
  Slot 6: R2 (128) -> T800 Mid MaxFB

Feintuning-Tipps:
-----------------
- B2 -> Dash -> 1,2,1: Falls der Dash nach B2 (399984 us = 24f) nicht sauber ausloest, erhoehe
  diesen waitDuration-Wert um +33332 us (+2 Frames).
- Infiltrator Toss (DB2 AMP) -> Dash: Falls der Dash nach dem zweiten R1 (499980 us = 30f) zu
  frueh startet, in 2-Frame-Schritten (+33332 us) verlaengern.
- Variations-Hinweis: Routen mit DBF2 funktionieren sowohl mit Base "Gorilla Press Slam" als auch
  mit "Albi Back Breaker". Kombi A/B/C & 12b benoetigen "Infiltrator Toss" (DB2), Kombi B zusaetzlich
  "Running Man" (BF4), Kombi D benoetigt "Vice Grip" + "Incapacitator".

Import-Hinweis:
---------------
- Einzelne Combo: Inhalt einer Datei aus einzel_advanced/ kopieren und im GP2040-CE Web-Configurator
  (http://192.168.7.1) unter Add-Ons Configuration -> Input Macro -> [Slot] -> Advanced einfuegen.
- Backup-Block: In der exportierten .gp2040-Datei den bestehenden "macro"-Block ersetzen und mit
  aktiviertem "Add-Ons"-Haekchen wieder importieren.
- MK11 Einstellungen: Release Check AUS, Input Window Timing LANG, Krushing Blows gehalten AUS.
