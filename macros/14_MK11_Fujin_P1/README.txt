GP2040-CE - MK11 Fujin (Alle P1 Combos + Kombi A-D, 16,666 ms = 1 Frame)
=======================================================================

Inhalt:
-------
- einzel_advanced/
    01 - 08  : Standard-Midscreen-BnBs (4,2 / 1,2 / B1,1 / F3 -> Tornado DB2 Meterless -> Dash -> 4,2 -> Wind Kicks DB4 [AMP], Sky Wakka DU AMP, Air Slam DB2 AMP & Midscreen Fatal Blow)
    09 - 12  : Corner Optimal Loops (0-Bar 4,2 -> Tornado -> 4,2 -> DB4, F3 Low Corner Loop, Air Slam + F3,1 KB Cashout & Corner Fatal Blow)
    13 - 17d : Krushing Blows (F4,3 Flying Knee KB -> Air Slam -> F3,1 KB, D2 KB Follow-up, 8+ Hit F3,1 KB) & 5 Brutalities (Winded, Up Up And Away, Dust In The Wind, Twisted, Breathless)
    18a - 18f: Instant Specials (Air Slam / Tornado DB2 AMP, Wind Kicks / Warped Needle DB4 AMP, Sky Wakka DU AMP, Wind Push / Krossbow BF1 AMP, Pressure Bomb DB3, Jet Stream DD3)
    19a - 19d: Fatality 1 (Wind Blade, Fern), Fatality 2 (Twisted Twister, Nah), Stage Fatality (Nah) & Friendship (Let's Go Fly A Kite, Mittel)
    20 - 23  : Die 4 staerksten kombinierten Super-Combos (Kombi A - D, P1)
- supercombos_p2/ -> P2-Versionen der 4 Super-Combos (Kombi A - D)
- Fujin_P1_8Slot_Kombi_MacroBlock.json    -> 8-Slot Backup-Block inkl. Kombi A, B, C & D
- Fujin_P1_8Slot_Standard_MacroBlock.json -> Klassischer 8-Slot Backup-Block (Tornado / Sky Wakka)
- Fujin_P1_6Slot_MacroBlock.json          -> Kompakter 6-Slot Backup-Block

Alle Timings sind exakte Vielfache von 16666 us (1 Frame = 16,666 ms) inkl. 2f-Neutralpuffer
und Doppel-Taps auf R1 (AMP) sowie L2+R2 (Fatal Blow).

Trigger-Belegung im 8-Slot Kombi-Block (useMacroTriggerButton: 1, macroType: 3 Hold to Repeat):
-----------------------------------------------------------------------------------------------
  Slot 1: Macro + B3 (4)   -> Fuj 42 Torn 0B   (0-Bar Base: 4,2 -> DB2 Tornado -> Dash -> 4,2 -> DB4 Wind Kicks)
  Slot 2: Macro + B4 (8)   -> Fuj B11212 SW    (Sky Wakka: B1,1,2,1,2 -> DU AMP -> 4,2 -> DB4)
  Slot 3: Macro + R1 (32)  -> Fuj 42 AirSlam   (Air Slam: 4,2 -> DB2 AMP Air Slam -> J2 -> B1,1 -> DB4)
  Slot 4: Macro + L1 (16)  -> Fuj KombiA Twst  (Downburst/Twister: 1,2 -> DB2 -> Dash -> 4,2 -> DB2 AMP Twister -> 4 -> DB4)
  Slot 5: Macro + B1 (1)   -> Fuj KombiB SW+AS (Meta 2-Bar + KB: B1,1 -> DU AMP -> 4,2 -> DB2 AMP Air Slam -> F3,1 KB)
  Slot 6: Macro + B2 (2)   -> Fuj KombiC KneeKB(Corner nach F4,3 KB: 3 -> DB2 -> 1,2 -> DB2 AMP Air Slam -> F3,1 KB)
  Slot 7: Macro + R2 (128) -> Fuj KombiD 2B+FB (2-Bar + FB: B1,1 -> DU AMP -> 4,2 -> DB2 AMP Air Slam -> 4,2 -> Fatal Blow)
  Slot 8: Macro + L2 (64)  -> Fuj Mid MaxFB    (0-Bar + FB: 4,2 -> DB2 Tornado -> Dash -> 4,2 -> Fatal Blow)

Trigger-Belegung im 6-Slot Block (Macro + Taste):
-------------------------------------------------
  Slot 1: B3 (4)   -> Fuj 42 Torn 0B
  Slot 2: B4 (8)   -> Fuj B11 Mid 0B
  Slot 3: R1 (32)  -> Fuj B11212 SW
  Slot 4: B1 (1)   -> Fuj Corner 0B
  Slot 5: B2 (2)   -> Fuj KombiB SW+AS
  Slot 6: R2 (128) -> Fuj Mid MaxFB

Feintuning-Tipps:
-----------------
- Meterless Tornado (DB2) Steuerung: Der Schluessel fuer Fujins Tornado-Combos ist der verzoegerte
  Vorwaerts-Druck (erst kurz senkrecht steigen, dann FWD halten, damit der letzte Active Frame den
  Gegner hochwirft). Falls der Gegner vor dem Dash zu frueh faellt, passe waitDuration bei DB2
  (166660 - 233324 us = 10f - 14f) oder die Haltezeit von FWD (299988 us = 18f) in 2-Frame-Schritten
  (+/-33332 us) an.
- Sky Wakka (DU AMP) -> 4,2: Falls 4,2 nach dem Sky-Wakka-Bounce noch zu frueh kommt, erhoehe
  waitDuration beim zweiten R1 (433316 us = 26f) um +33332 us (+2 Frames).
- Variations-Hinweis:
  * Base / Airsenal + Sky Wakka + Wind Push (Pro-Meta): deckt 01 - 05, 07 - 10, 12, 14, 15 ab.
  * Sky Wakka + Air Slam (Custom-Meta): deckt 05, 06, 11, 13, 15 sowie Kombi B, C & D ab.
  * Downburst (Twister + Airsenal): deckt 01 - 04, 07 - 10, 12, 14 sowie Kombi A ab.

Import-Hinweis:
---------------
- Einzelne Combo: Inhalt einer Datei aus einzel_advanced/ kopieren und im GP2040-CE Web-Configurator
  (http://192.168.7.1) unter Add-Ons Configuration -> Input Macro -> [Slot] -> Advanced einfuegen.
- Backup-Block: In der exportierten .gp2040-Datei den bestehenden "macro"-Block ersetzen und mit
  aktiviertem "Add-Ons"-Haekchen wieder importieren.
- MK11 Einstellungen: Release Check AUS, Input Window Timing LANG, Krushing Blows gehalten AUS.
