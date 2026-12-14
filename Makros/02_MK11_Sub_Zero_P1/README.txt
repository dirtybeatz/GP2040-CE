GP2040-CE - MK11 Sub-Zero (Alle P1 Combos + Kombi A-D, 16,666 ms = 1 Frame)
==========================================================================

Inhalt:
-------
- einzel_advanced/
    01 - 08  : Standard-Midscreen-BnBs (B1,4 / B3,2 Low / F2 Overhead / 1,2 7f-Punish -> Ice Ball DF1 / Rising Ice DB3 AMP / Deep Freeze DF1 AMP -> Slide BF3 [AMP], 0-Bar Unbreakable & Midscreen Fatal Blow)
    09 - 12  : Corner Optimal Loops (B3,2 -> DF1 -> J3 -> 2 -> 2 -> 2,1 -> Slide AMP, 0-Bar 1,2,4 KB Cashout, Avalanche Arctic Trap DB2 Oki-Setup & Corner Fatal Blow)
    13 - 17d : Anti-Air S1 Starter, D2 KB Follow-up, Avalanche Safe Overhead Mixup (F2 -> DF4 AMP Creeping Ice) & 5 Brutalities (Off With Your Head, Seeing Double, Frost Bite, Dancing On The Ceiling, Out Cold)
    18a - 18f: Instant Specials (Ice Ball DF1, Deep Freeze DF1 AMP, Slide / Cold Shoulder BF3 AMP, Rising Ice DB3 AMP, Creeping Ice DF4 AMP, Arctic Trap DB2)
    19a - 19d: Fatality 1 (Ice-Cutioner, Mittel), Fatality 2 (Frozen In Time, Mittel), Stage Fatality (Nah) & Friendship (Frosty Treats, Mittel)
    20 - 23  : Die 4 staerksten kombinierten Super-Combos (Kombi A - D, P1)
- supercombos_p2/ -> P2-Versionen der 4 Super-Combos (Kombi A - D)
- SubZero_P1_8Slot_Kombi_MacroBlock.json    -> 8-Slot Backup-Block inkl. Kombi A, B, C & D
- SubZero_P1_8Slot_Standard_MacroBlock.json -> Klassischer 8-Slot Backup-Block (50/50 + Rising Ice)
- SubZero_P1_6Slot_MacroBlock.json          -> Kompakter 6-Slot Backup-Block

Alle Timings sind exakte Vielfache von 16666 us (1 Frame = 16,666 ms) inkl. 2f-Neutralpuffer
und Doppel-Taps auf R1 (AMP) sowie L2+R2 (Fatal Blow).

Trigger-Belegung im 8-Slot Kombi-Block (useMacroTriggerButton: 1, macroType: 3 Hold to Repeat):
-----------------------------------------------------------------------------------------------
  Slot 1: Macro + B3 (4)   -> SubZ Low BnB P1   (50/50 Low: B3,2 -> DF1 -> J2 -> B1,4,3 -> BF3 AMP)
  Slot 2: Macro + B4 (8)   -> SubZ OH Slide P1  (50/50 Overhead: F2 -> BF3 AMP)
  Slot 3: Macro + R1 (32)  -> SubZ Corner 1B    (Corner: B3,2 -> DF1 -> J3 -> 2 -> 2 -> 2,1 -> BF3 AMP)
  Slot 4: Macro + L1 (16)  -> SubZ KombiA KB    (F2 -> DB3 AMP Rising Ice -> B1,4 -> DF1 -> J2 -> 1,2,4 KB)
  Slot 5: Macro + B1 (1)   -> SubZ KombiB FB    (F2 -> DB3 AMP Rising Ice -> B1,4 -> DF1 -> J2 -> B1,4,3 -> Fatal Blow)
  Slot 6: Macro + B2 (2)   -> SubZ KombiC 0BKB  (Corner Doppel-KB nach D2 KB: DF1 -> J3 -> 2 -> 2 -> 1,2,4 KB)
  Slot 7: Macro + R2 (128) -> SubZ KombiD Crnr2 (Corner 2-Bar Rising Ice: F2 -> DB3 AMP -> B1,4 -> DF1 -> J3 -> 2 -> 2 -> 2,1 -> BF3 AMP)
  Slot 8: Macro + L2 (64)  -> SubZ Mid MaxFB    (Midscreen + FB: B3,2 -> DF1 -> J2 -> B1,4,3 -> Fatal Blow)

Trigger-Belegung im 6-Slot Block (Macro + Taste):
-------------------------------------------------
  Slot 1: B3 (4)   -> SubZ Low BnB P1
  Slot 2: B4 (8)   -> SubZ OH Slide P1
  Slot 3: R1 (32)  -> SubZ OH RisIce 2B
  Slot 4: B1 (1)   -> SubZ Corner 1B
  Slot 5: B2 (2)   -> SubZ KombiA KB
  Slot 6: R2 (128) -> SubZ Mid MaxFB

Feintuning-Tipps:
-----------------
- Ice Ball (DF1) -> J2 / J3: Die bewaehrte Wartezeit von 883298 us (53f) laesst den Eisball
  sicher einfrieren, bevor der Sprung startet. Im Corner verkuerzt sich die J3-Verzoegerung
  auf 266656 us (16f), gefolgt von 333320 us (20f) fuer den S2-Loop.
- Rising Ice (DB3 AMP) -> B1,4: Falls B1,4 nach dem zweiten R1 etwas zu frueh kommt, erhoehe
  waitDuration beim zweiten R1 (599976 us = 36f Midscreen / 566644 us = 34f Corner) um
  +33332 us (+2 Frames).
- Variations-Hinweis:
  * Base + Rising Ice (DB3): deckt 01 - 06, 08 - 10, 12 - 14, 16 sowie alle 4 Super-Combos
    (Kombi A - D) ab!
  * Dead of Winter (Deep Freeze DF1 AMP + Cold Shoulder BF3): fuer Datei 07 & 17a.
  * Avalanche (Creeping Ice DF4 + Arctic Trap DB2): fuer Datei 11, 15 & 17b.

Import-Hinweis:
---------------
- Einzelne Combo: Inhalt einer Datei aus einzel_advanced/ kopieren und im GP2040-CE Web-Configurator
  (http://192.168.7.1) unter Add-Ons Configuration -> Input Macro -> [Slot] -> Advanced einfuegen.
- Backup-Block: In der exportierten .gp2040-Datei den bestehenden "macro"-Block ersetzen und mit
  aktiviertem "Add-Ons"-Haekchen wieder importieren.
- MK11 Einstellungen: Release Check AUS, Input Window Timing LANG, Krushing Blows gehalten AUS.
