GP2040-CE - MK11 Kung Lao (Alle P1 Combos + Kombi A-D, 16,666 ms = 1 Frame)
==========================================================================

Inhalt:
-------
- einzel_advanced/
    01 - 08  : Standard-Midscreen-BnBs (F1,3 / 2,1,2,1,2 / F2,1 / B3,2 / 1,2,1 -> Spin DF1 -> J3 -> Dive Kick D4 AMP, Lotus Fist DB1 AMP, Spiritual Guidance DB4 -> 2 & Midscreen Fatal Blow)
    09 - 12  : Corner Optimal Loops (0-Bar F1,3 -> DF1 -> J2 -> 2,1,2,1,2 -> BF2, 1-Bar B3,2 / 2,1,2,1,2 Doppel-Spin -> J3 -> D4 & Corner Max-Damage Doppel-Spin Fatal Blow)
    13 - 17d : Krushing Blows (Flowing Water F2,1,4 KB, D2 KB Follow-up), 0-Bar Meterless BnB & 5 Brutalities (Beaten And Broken, Buzz Saw, Off With Your Head, Not Holding Back, Mind Blown)
    18a - 18f: Instant Specials (Spin DF1 AMP, Orbiting Hat DB1 AMP, Z Hat DB2, Teleport Throw DU -> 3, Hat Toss BF2 AMP, Spiritual Guidance Soul Burst DB4 -> 2)
    19a - 19d: Fatality 1 (Headed Nowhere, Nah), Fatality 2 (Meat Slicer, Nah), Stage Fatality (Nah) & Friendship (Kung-Ductor, Mittel)
    20 - 23  : Die 4 staerksten kombinierten Super-Combos (Kombi A - D, P1)
- supercombos_p2/ -> P2-Versionen der 4 Super-Combos (Kombi A - D)
- KungLao_P1_8Slot_Kombi_MacroBlock.json    -> 8-Slot Backup-Block inkl. Kombi A, B, C & D
- KungLao_P1_8Slot_Standard_MacroBlock.json -> Klassischer 8-Slot Backup-Block (Universal / Lotus Fist)
- KungLao_P1_6Slot_MacroBlock.json          -> Kompakter 6-Slot Backup-Block

Alle Timings sind exakte Vielfache von 16666 us (1 Frame = 16,666 ms) inkl. 2f-Neutralpuffer
und Doppel-Taps auf R1 (AMP) sowie L2+R2 (Fatal Blow).

Trigger-Belegung im 8-Slot Kombi-Block (useMacroTriggerButton: 1, macroType: 3 Hold to Repeat):
-----------------------------------------------------------------------------------------------
  Slot 1: Macro + B3 (4)   -> KungLao 1Bar BnB   (F1,3 -> DF1 -> J3 -> D4 AMP)
  Slot 2: Macro + B4 (8)   -> KungLao Low B32    (B3,2 -> DF1 -> J3 -> D4 AMP)
  Slot 3: Macro + R1 (32)  -> KungLao 7f 121     (1,2,1 -> DF1 -> J3 -> D4 AMP)
  Slot 4: Macro + L1 (16)  -> KungLao KombiA 2Sp (Universal Doppel-Spin: 2,1,2,1,2 -> DF1 -> F4 -> DF1 AMP -> J3 -> D4 AMP)
  Slot 5: Macro + B1 (1)   -> KungLao KombiB Hat (Lotus Fist: F2,1 -> DB1 AMP -> F1 -> DF1 -> F4 -> DF1 AMP -> J3 -> D4)
  Slot 6: Macro + B2 (2)   -> KungLao KombiC KBF (Flowing Water KB: F2,1,4 KB -> 2,1 -> DF1 -> F4 -> DF1 AMP -> F4 -> Fatal Blow)
  Slot 7: Macro + R2 (128) -> KungLao KombiD Spi (Spiritual Guidance: 2,1,2,1,2 -> DB4 -> 2 -> F4 -> DF1 -> F4 -> DF1 AMP -> J3 -> D4)
  Slot 8: Macro + L2 (64)  -> KungLao Mid MaxFB  (2,1,2,1,2 -> DF1 -> F4 -> Fatal Blow)

Trigger-Belegung im 6-Slot Block (Macro + Taste):
-------------------------------------------------
  Slot 1: B3 (4)   -> KungLao 1Bar BnB
  Slot 2: B4 (8)   -> KungLao Low B32
  Slot 3: R1 (32)  -> KungLao 7f 121
  Slot 4: B1 (1)   -> KungLao KombiA 2Sp
  Slot 5: B2 (2)   -> KungLao KombiC KBF
  Slot 6: R2 (128) -> KungLao Mid MaxFB

Feintuning-Tipps:
-----------------
- Doppel-Spin (DF1 -> F4 -> DF1 AMP): Alle bewaehrten Timings aus dem Master-Paket wurden
  1:1 uebernommen (666640 us = 40f nach normalem Spin, 199992 us = 12f bei F4, 733304 us = 44f
  nach AMP-Spin). Bei leichtem Online-Delay einfach in 2-Frame-Schritten (+/-33332 us) anpassen.
- Dive Kick AMP (J3 -> D4 AMP): Hold-to-Repeat erlaubt einfaches Meter-Sparen — laesst du die
  Makro-Taste nach D4 los, endet die Combo sauber mit 0 bzw. 1 Balken ohne den R1-Doppel-Tap.
- Variations-Hinweis:
  * Universal / Hat Tricks (Z Hat DB2 + Teleport): deckt 01 - 05, 08 - 16, 20 & 22 ab.
  * Lotus Fist (Orbiting Hat DB1): zusaetzlich fuer Datei 06 & Kombi B (21).
  * Spiritual Guidance (DB4 -> 2): zusaetzlich fuer Datei 07 & Kombi D (23).

Import-Hinweis:
---------------
- Einzelne Combo: Inhalt einer Datei aus einzel_advanced/ kopieren und im GP2040-CE Web-Configurator
  (http://192.168.7.1) unter Add-Ons Configuration -> Input Macro -> [Slot] -> Advanced einfuegen.
- Backup-Block: In der exportierten .gp2040-Datei den bestehenden "macro"-Block ersetzen und mit
  aktiviertem "Add-Ons"-Haekchen wieder importieren.
- MK11 Einstellungen: Release Check AUS, Input Window Timing LANG, Krushing Blows gehalten AUS.
