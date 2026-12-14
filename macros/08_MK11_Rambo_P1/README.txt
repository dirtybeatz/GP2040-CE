GP2040-CE - MK11 John Rambo (Alle P1 Combos + Kombi A-D, 16,666 ms = 1 Frame)
============================================================================

Inhalt:
-------
- einzel_advanced/
    01 - 08  : Standard-Midscreen-BnBs (B2,2 / B3,3 / F1,2 / 1,2 -> DB3 AMP Snare Trap -> F3 -> B2,2,1 -> DB4 / BF4 AMP / DB2 AMP / Fatal Blow)
    09 - 12b : Corner Optimal Loops (DB3 AMP -> J3 -> B2,2,1 -> DB4 / BF4 AMP / Commando Restand, Claymore Setup & Corner Max-Damage Fatal Blow)
    13 - 17c : Krushing Blows (F4 Armor-Breaker KB, D2 KB) & 5 Brutalities (Target Practice, Splitting Headache, Stomach Pains, Spray and Pray, Silenced)
    18a - 18f: 6 Instant Specials (Snare Trap DB3 AMP, Whip/Mace Trap DB4 AMP, Savage Slide/Shoulder Roll BF4 AMP, FUBAR DBF1 AMP, Leopard Krawl Grab, Hidden M60 DB2 AMP)
    19a - 19d: Fatality 1 (Straight To Valhalla, Weit), Fatality 2 (Parrilla Thrilla, Nah), Stage Fatality (Nah) & Friendship (Demolition Man, Mittel)
    20 - 23  : Die 4 staerksten kombinierten Super-Combos (Kombi A - D, P1)
- supercombos_p2/ -> P2-Versionen der 4 Super-Combos (Kombi A - D)
- Rambo_P1_8Slot_Kombi_MacroBlock.json    -> 8-Slot Backup-Block inkl. Kombi A, B, C & D
- Rambo_P1_8Slot_Standard_MacroBlock.json -> Klassischer 8-Slot Backup-Block (Standard)
- Rambo_P1_6Slot_MacroBlock.json          -> Kompakter 6-Slot Backup-Block

Alle Timings sind exakte Vielfache von 16666 us (1 Frame = 16,666 ms) inkl. 2f-Neutralpuffer
und Doppel-Taps auf R1 (AMP) sowie L2+R2 (Fatal Blow).

Trigger-Belegung im 8-Slot Kombi-Block (useMacroTriggerButton: 1, macroType: 3 Hold to Repeat):
-----------------------------------------------------------------------------------------------
  Slot 1: Macro + B3 (4)   -> RB B22 1Bar BnB   (B2,2 -> DB3 AMP -> F3 -> B2,2,1 -> DB4 Whip Trap)
  Slot 2: Macro + B4 (8)   -> RB B33 1Bar BnB   (B3,3 -> DB3 AMP -> F3 -> B2,2,1 -> DB4 Whip Trap)
  Slot 3: Macro + R1 (32)  -> RB 8f 12 Punish   (1,2 -> DB3 AMP -> F3 -> B2,2,1 -> DB4 Whip Trap)
  Slot 4: Macro + L1 (16)  -> RB KombiA 2KB     (nach F4/D2 KB: Dash -> B2,2 -> DB3 AMP -> F3 -> B2,2,1 -> BF4 AMP [3. Slide KB!])
  Slot 5: Macro + B1 (1)   -> RB KombiB CrnrKB  (Corner: B2,2 -> DB3 AMP -> J3 -> B2,2,1 -> DB4 AMP [3x Mace Trap = KB!])
  Slot 6: Macro + B2 (2)   -> RB KombiC KB+FB   (nach F4/D2 KB: Dash -> B2,2 -> DB3 AMP -> F3 -> B2,2,1 -> Fatal Blow)
  Slot 7: Macro + R2 (128) -> RB KombiD FUBAR   (B3,3 -> DB3 AMP -> F3 -> B2,2,1 -> DBF1 AMP FUBAR)
  Slot 8: Macro + L2 (64)  -> RB Mid MaxFB P1   (B2,2 -> DB3 AMP -> F3 -> B2,2,1 -> Fatal Blow)

Trigger-Belegung im 6-Slot Block (Macro + Taste):
-------------------------------------------------
  Slot 1: B3 (4)   -> RB B22 1Bar BnB
  Slot 2: B4 (8)   -> RB B33 1Bar BnB
  Slot 3: R1 (32)  -> RB 8f 12 Punish
  Slot 4: B1 (1)   -> RB Corner J3 BnB
  Slot 5: B2 (2)   -> RB KombiA 2KB
  Slot 6: R2 (128) -> RB Mid MaxFB P1

Feintuning-Tipps:
-----------------
- Snare Trap (DB3 AMP) -> F3: Falls F3 nach dem zweiten R1 (566644 us = 34f) nicht rechtzeitig
  ausloest, erhoehe diesen waitDuration-Wert schrittweise um +33332 us (+2 Frames).
- F3 -> B2,2,1 Link: Falls B2 zu frueh oder zu spaet trifft, passe den Wait bei F3 (366652 us = 22f)
  in 2-Frame-Schritten (+/-33332 us) an.
- Variations-Hinweis: Alle Snare-Trap-Routen benoetigen "Snare Trap" (DB3). Kombi B benoetigt
  zusaetzlich "Mace Trap" (DB4); Kombi D benoetigt "FUBAR" (DBF1); Slot 06 & 18f benoetigen "Hidden M60" (DB2).

Import-Hinweis:
---------------
- Einzelne Combo: Inhalt einer Datei aus einzel_advanced/ kopieren und im GP2040-CE Web-Configurator
  (http://192.168.7.1) unter Add-Ons Configuration -> Input Macro -> [Slot] -> Advanced einfuegen.
- Backup-Block: In der exportierten .gp2040-Datei den bestehenden "macro"-Block ersetzen und mit
  aktiviertem "Add-Ons"-Haekchen wieder importieren.
- MK11 Einstellungen: Release Check AUS, Input Window Timing LANG, Krushing Blows gehalten AUS.
