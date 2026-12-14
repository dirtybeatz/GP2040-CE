GP2040-CE - MK11 Spawn (Alle P1 Combos + Kombi A-D, 16,666 ms = 1 Frame)
=======================================================================

Inhalt:
-------
- einzel_advanced/
    01 - 08  : Standard-Midscreen-BnBs (F2,3 / F2,1 / 3,4 / 1,1 / B1,2 -> Charging Hellspawn BF3 AMP -> 2,4 -> Fatal Phantasm DB3 / 2-Bar Double BF3 AMP -> D2 / Fatal Blow)
    09 - 12  : Corner Optimal Loops (B1,2 -> 3,4 -> BF3 AMP -> 3,4 -> DB3, 2-Bar F2,3 -> DB3 AMP, 0-Bar B1,2 -> 3,4 -> 1,1 -> DB3 & Corner Fatal Blow)
    13 - 17d : Krushing Blows (Corner Forward Throw F+L1 KB, D2 KB Follow-up), F4,1,3 Shimmy & 5 Brutalities (Severed, To Hell, Chain Reaction, Hell's Hand, Speared)
    18a - 18f: Instant Specials (Charging Hellspawn / War Club BF3 AMP, Fatal Phantasm / Raising Hell DB3 AMP, Necro Blast BF1 AMP, Unholy Veil / Hell Chain BF2, Soul Forfeit BDF4, Invoking The Legion DF4)
    19a - 19d: Fatality 1 (Rest In Pieces, Mittel), Fatality 2 (Unchained, Mittel), Stage Fatality (Nah) & Friendship (Hellish Desires, Mittel)
    20 - 23  : Die 4 staerksten kombinierten Super-Combos (Kombi A - D, P1)
- supercombos_p2/ -> P2-Versionen der 4 Super-Combos (Kombi A - D)
- Spawn_P1_8Slot_Kombi_MacroBlock.json    -> 8-Slot Backup-Block inkl. Kombi A, B, C & D
- Spawn_P1_8Slot_Standard_MacroBlock.json -> Klassischer 8-Slot Backup-Block (The One / Charging Hellspawn)
- Spawn_P1_6Slot_MacroBlock.json          -> Kompakter 6-Slot Backup-Block

Alle Timings sind exakte Vielfache von 16666 us (1 Frame = 16,666 ms) inkl. 2f-Neutralpuffer
und Doppel-Taps auf R1 (AMP) sowie L2+R2 (Fatal Blow).

Trigger-Belegung im 8-Slot Kombi-Block (useMacroTriggerButton: 1, macroType: 3 Hold to Repeat):
-----------------------------------------------------------------------------------------------
  Slot 1: Macro + B3 (4)   -> Spwn F23 BnB P1   (F2,3 -> BF3 AMP -> 2,4 -> DB3 Restand)
  Slot 2: Macro + B4 (8)   -> Spwn B12 1Bar P1  (B1,2 -> 2,4 -> BF3 AMP -> 2,4 -> DB3 Restand)
  Slot 3: Macro + R1 (32)  -> Spwn 34 Range P1  (3,4 -> BF3 AMP -> Dash -> 2,4 -> DB3 Restand)
  Slot 4: Macro + L1 (16)  -> Spwn KombiA 2B    (2-Bar Max: B1,2 -> 3,4 -> BF3 AMP -> 2,4 -> BF3 AMP -> D2)
  Slot 5: Macro + B1 (1)   -> Spwn KombiB Rest  (2-Bar Restand: B1,2 -> 3,4 -> BF3 AMP -> 2,4 -> DB3 AMP)
  Slot 6: Macro + B2 (2)   -> Spwn KombiC ThrKB (Corner Back-in-Corner Throw KB: F+L1 KB -> 2,4 -> BF3 AMP -> 2,4 -> BF3 AMP -> D2)
  Slot 7: Macro + R2 (128) -> Spwn KombiD 2B+FB (2-Bar Cashout: B1,2 -> 3,4 -> BF3 AMP -> 2,4 -> BF3 AMP -> 2,4 -> Fatal Blow)
  Slot 8: Macro + L2 (64)  -> Spwn Mid MaxFB    (1-Bar + FB: B1,2 -> 2,4 -> BF3 AMP -> 2,4 -> Fatal Blow)

Trigger-Belegung im 6-Slot Block (Macro + Taste):
-------------------------------------------------
  Slot 1: B3 (4)   -> Spwn F23 BnB P1
  Slot 2: B4 (8)   -> Spwn 7f 11 Punish
  Slot 3: R1 (32)  -> Spwn B12 1Bar P1
  Slot 4: B1 (1)   -> Spwn Corner 1B
  Slot 5: B2 (2)   -> Spwn KombiA 2B
  Slot 6: R2 (128) -> Spwn Mid MaxFB

Feintuning-Tipps:
-----------------
- Charging Hellspawn (BF3 AMP) -> 2,4 / 3,4: Falls 2,4 nach dem zweiten R1 etwas zu frueh oder
  zu spaet startet, passe waitDuration beim zweiten R1 (499980 us = 30f Midscreen / 466648 us = 28f
  Corner) in 2-Frame-Schritten (+/-33332 us) an.
- B1,2 Launcher -> 2,4 / 3,4: Falls der Follow-up nach dem B1,2-Overhead-Launch zu frueh kommt,
  erhoehe waitDuration bei 2 (399984 us = 24f) um +33332 us (+2 Frames).
- Variations-Hinweis: Fast alle Routen nutzen "Charging Hellspawn" (BF3, 2 Slots) + "Fatal Phantasm"
  (DB3, Standard-Restand). Als 3. Kustom-Slot eignen sich "Soul Forfeit" (BDF4), "Invoking The Legion"
  (DF4), "(Air) Leetha Glide" (DB2) oder "Plasm Pool" (DB1).

Import-Hinweis:
---------------
- Einzelne Combo: Inhalt einer Datei aus einzel_advanced/ kopieren und im GP2040-CE Web-Configurator
  (http://192.168.7.1) unter Add-Ons Configuration -> Input Macro -> [Slot] -> Advanced einfuegen.
- Backup-Block: In der exportierten .gp2040-Datei den bestehenden "macro"-Block ersetzen und mit
  aktiviertem "Add-Ons"-Haekchen wieder importieren.
- MK11 Einstellungen: Release Check AUS, Input Window Timing LANG, Krushing Blows gehalten AUS.
