GP2040-CE - MK11 Liu Kang (Alle P1 Combos + Kombi A-D, 16,666 ms = 1 Frame)
==========================================================================

Inhalt:
-------
- einzel_advanced/
    01 - 08  : Standard-Midscreen-BnBs (F4,3 / B1,2,4 / 1,2,3 / B3,4 / F3,3,3,3 -> BF4 1-2x AMP / BF3 AMP / Fatal Blow)
    09 - 12  : Corner Low-Fireball-Loops (DB1 AMP) & 0-Bar Corner-Loop
    13 - 17d : Krushing Blows (F4,3,U3 KB, D2 KB, Air Fireball -> Flying Kick KB) & 5 Brutalities (Take You For A Ride, Get Chucked, One Inch Death Strike, The Chosen One, Insert Koin)
    18a - 18f: Instant Specials (Dragon Parry DB3 AMP, Low Fireball DB1 AMP, Dragon Fire DB4, Kusari Slam DBF2 AMP, Bicycle Kick BF4 2x AMP, Flying Dragon Kick BF3 AMP)
    19a - 19d: Fatality 1 (Burn Out, Nah), Fatality 2 (Belly of the Beast, Mittel), Stage Fatality (Nah) & Friendship (Shaolin Hustle, Mittel)
    20 - 23  : Die 4 staerksten kombinierten Super-Combos (Kombi A - D, P1)
- supercombos_p2/ -> P2-Versionen der 4 Super-Combos (Kombi A - D)
- LiuKang_P1_8Slot_Kombi_MacroBlock.json    -> 8-Slot Backup-Block inkl. Kombi A, B, C & D
- LiuKang_P1_8Slot_Standard_MacroBlock.json -> Klassischer 8-Slot Backup-Block (Standard)
- LiuKang_P1_6Slot_MacroBlock.json          -> Kompakter 6-Slot Backup-Block

Alle Timings sind exakte Vielfache von 16666 us (1 Frame = 16,666 ms) inkl. 2f-Neutralpuffer
und Doppel-Taps auf R1 (AMP / Further AMP) sowie L2+R2 (Fatal Blow).

Trigger-Belegung im 8-Slot Kombi-Block (useMacroTriggerButton: 1, macroType: 3 Hold to Repeat):
-----------------------------------------------------------------------------------------------
  Slot 1: Macro + B3 (4)   -> LK F43 Bike 2AMP  (F4,3 -> BF4 AMP -> Further AMP; vor 2. R1 loslassen = 1 Balken!)
  Slot 2: Macro + B4 (8)   -> LK B124 9f Mid    (B1,2,4 -> BF4 AMP -> Further AMP)
  Slot 3: Macro + R1 (32)  -> LK B34 Low BnB    (B3,4 -> BF4 AMP -> Further AMP)
  Slot 4: Macro + L1 (16)  -> LK KombiA 2KB     (Corner: F4,3,U3 KB -> 3,4 -> DB1 AMP -> 3,4 -> 1,2,3 -> BF4 AMP)
  Slot 5: Macro + B1 (1)   -> LK KombiB BuffKB  (DB4 Buff -> F4,3,U3 KB -> 3,4 -> 1,2,3 -> BF4 AMP -> Further AMP)
  Slot 6: Macro + B2 (2)   -> LK KombiC KB+FB   (Universal: F4,3,U3 KB -> 3,4 -> 1,2,3 -> Fatal Blow)
  Slot 7: Macro + R2 (128) -> LK KombiD Crnr2B  (Corner: F3,3,3,3 -> 3,4 -> DB1 AMP -> 1,2,3 -> BF3 AMP)
  Slot 8: Macro + L2 (64)  -> LK AirFB FlyKB    (Jump Fwd -> Air BF1 -> BF3 Krushing Blow)

Trigger-Belegung im 6-Slot Block (Macro + Taste):
-------------------------------------------------
  Slot 1: B3 (4)   -> LK F43 Bike 2AMP
  Slot 2: B4 (8)   -> LK B124 9f Mid
  Slot 3: R1 (32)  -> LK B34 Low BnB
  Slot 4: B1 (1)   -> LK F3333 Launch
  Slot 5: B2 (2)   -> LK Corner DB1
  Slot 6: R2 (128) -> LK KombiC KB+FB

Feintuning-Tipps:
-----------------
- Hold-to-Repeat Meter-Kontrolle: Alle 2-Bar Bicycle-Kick-Routen (BF4 AMP -> Further AMP) lassen sich
  durch Loslassen nach dem ersten R1-Doppel-Tap ganz flexibel als 1-Bar-Combo spielen!
- F4,3,U3 KB Pop-up: Falls 3,4 nach U3 zu frueh startet, waitDuration bei U3 (633308 us = 38f) um
  +33332 us (+2 Frames) erhoehen.
- Corner DB1 AMP (Low Fireball): Falls der Follow-up 3,4 oder 1,2,3 nach dem zweiten R1 nicht sofort
  greift, waitDuration (433316 us = 26f) in 2-Frame-Schritten (+33332 us) anpassen.

Import-Hinweis:
---------------
- Einzelne Combo: Inhalt einer Datei aus einzel_advanced/ kopieren und im GP2040-CE Web-Configurator
  (http://192.168.7.1) unter Add-Ons Configuration -> Input Macro -> [Slot] -> Advanced einfuegen.
- Backup-Block: In der exportierten .gp2040-Datei den bestehenden "macro"-Block ersetzen und mit
  aktiviertem "Add-Ons"-Haekchen wieder importieren.
- MK11 Einstellungen: Release Check AUS, Input Window Timing LANG, Krushing Blows gehalten AUS.
