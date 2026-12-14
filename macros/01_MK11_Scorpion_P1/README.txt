GP2040-CE - MK11 Scorpion (Alle P1 Combos + Kombi A-D, 16,666 ms = 1 Frame)
==========================================================================

Inhalt:
-------
- einzel_advanced/
    01 - 08  : Standard-Midscreen-BnBs (B1,4 / F3,2 / 1,1 / F4,2 -> Hellport DB3 AMP -> Spear BF1 [AMP] / Death Spin DF4 / 2,1,2+4 Wrath Oki, Burning Spear Buff DB4 & 1-Bar/2-Bar Fatal Blow)
    09 - 12  : Corner Optimal Loops (F3,2 Corner Crusher, B1,4 Corner BnB, 2-Bar Burning Spear Double Spear & Corner Max-Damage Fatal Blow)
    13 - 17d : Reborn Air Demon Slam (J1 -> Air D+L1), Krushing Blows (D2 KB Follow-up), Anti-Air F4,2 & 5 Brutalities (Save Me A Slice, Demon's Blood, Beheaded, Crispy / Demon Dash, Spine Ripper)
    18a - 18f: Instant Specials (Hellport DB3 AMP, Spear BF1, Spear BF1 AMP, Death Spin DF4, Burning Spear DB4, Demon Dash BF2 AMP)
    19a - 19d: Fatality 1 (You're Next, Fern), Fatality 2 (Chain Reaction, Mittel), Stage Fatality (Nah) & Friendship (Teddy-ality, Mittel)
    20 - 23  : Die 4 staerksten kombinierten Super-Combos (Kombi A - D, P1)
- supercombos_p2/ -> P2-Versionen der 4 Super-Combos (Kombi A - D)
- Scorpion_P1_8Slot_Kombi_MacroBlock.json    -> 8-Slot Backup-Block inkl. Kombi A, B, C & D
- Scorpion_P1_8Slot_Standard_MacroBlock.json -> Klassischer 8-Slot Backup-Block (Searing Rage / Universal)
- Scorpion_P1_6Slot_MacroBlock.json          -> Kompakter 6-Slot Backup-Block

Alle Timings sind exakte Vielfache von 16666 us (1 Frame = 16,666 ms) inkl. 2f-Neutralpuffer
und Doppel-Taps auf R1 (AMP) sowie L2+R2 (Fatal Blow).

Trigger-Belegung im 8-Slot Kombi-Block (useMacroTriggerButton: 1, macroType: 3 Hold to Repeat):
-----------------------------------------------------------------------------------------------
  Slot 1: Macro + B3 (4)   -> Scorp 1Bar BnB P1   (B1,4 -> DB3 AMP -> F3,2 -> BF1 -> 2,1,2)
  Slot 2: Macro + B4 (8)   -> Scorp 2Bar Opt P1   (F3,2 -> DB3 AMP -> 4 -> BF1 AMP -> F3,2 -> DF4)
  Slot 3: Macro + R1 (32)  -> Scorp Corner 1B     (Corner: F3,2 -> 4 -> BF1 AMP -> 2,1,2 -> DF4)
  Slot 4: Macro + L1 (16)  -> Scorp KombiA 2KB    (Doppel-KB: 4 -> DB3 AMP -> 4 -> BF1 AMP -> J2 -> 2,1,2 KB)
  Slot 5: Macro + B1 (1)   -> Scorp KombiB BuffFB (DB4 Burning Spear -> F3,2 -> DB3 AMP -> 4 -> BF1 AMP -> F3,2 -> FB)
  Slot 6: Macro + B2 (2)   -> Scorp KombiC 7f2KB  (7f Punish 2-Bar: 1,1 -> DB3 AMP -> 4 -> BF1 AMP -> J2 -> 2,1,2 KB)
  Slot 7: Macro + R2 (128) -> Scorp KombiD 2xTP   (Double Teleport Max: F3,2 -> DB3 AMP -> J3 -> Air DB3 AMP -> Dash -> F3,2 -> DF4)
  Slot 8: Macro + L2 (64)  -> Scorp Mid MaxFB     (2-Bar + FB: F3,2 -> DB3 AMP -> 4 -> BF1 AMP -> F3,2 -> Fatal Blow)

Trigger-Belegung im 6-Slot Block (Macro + Taste):
-------------------------------------------------
  Slot 1: B3 (4)   -> Scorp 1Bar BnB P1
  Slot 2: B4 (8)   -> Scorp 2Bar Opt P1
  Slot 3: R1 (32)  -> Scorp 7f 11 Punish
  Slot 4: B1 (1)   -> Scorp Corner 1B
  Slot 5: B2 (2)   -> Scorp KombiA 2KB
  Slot 6: R2 (128) -> Scorp Mid MaxFB

Feintuning-Tipps:
-----------------
- Hellport (DB3 AMP) -> Follow-up: Die bewaehrten Timings (599976 us = 36f bis R1, danach
  633308 us = 38f fuer Standing 4 bzw. 666640 us = 40f fuer F3,2) laufen online stabil.
  Bei leichtem Delay einfach in 2-Frame-Schritten (+/-33332 us) nachjustieren.
- Spear (BF1 AMP) -> J2 / F3,2: Midscreen nutzt 533312 us (32f) bis R1, Corner nutzt die
  verkuerzte Speer-Flugzeit von 433316 us (26f).
- Variations-Hinweis: Die meisten Routen (01 - 12, 14 - 16, 20 - 23) sind fuer Searing Rage
  ("Death Spear Kombo" + "Burning Spear" DB4 + "Death Spin" DF4) optimiert. Fuer Datei 13
  wird "Air Demon Slam" (Reborn) und fuer Datei 17c "Demon Dash" (BF2) benoetigt.

Import-Hinweis:
---------------
- Einzelne Combo: Inhalt einer Datei aus einzel_advanced/ kopieren und im GP2040-CE Web-Configurator
  (http://192.168.7.1) unter Add-Ons Configuration -> Input Macro -> [Slot] -> Advanced einfuegen.
- Backup-Block: In der exportierten .gp2040-Datei den bestehenden "macro"-Block ersetzen und mit
  aktiviertem "Add-Ons"-Haekchen wieder importieren.
- MK11 Einstellungen: Release Check AUS, Input Window Timing LANG, Krushing Blows gehalten AUS.
