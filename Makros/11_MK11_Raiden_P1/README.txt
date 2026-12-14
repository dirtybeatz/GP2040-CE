GP2040-CE - MK11 Raiden (Alle P1 Combos + Kombi A-D, 16,666 ms = 1 Frame)
========================================================================

Inhalt:
-------
- einzel_advanced/
    01 - 08  : Standard-Midscreen-BnBs (B1,2 / B3,1 / F4 / 1,2 / 2,4,3 -> Storm Cell DB2 AMP -> Late J2 -> F4 -> BF3 / Unbreakable D2 / 2-Bar Double Storm Cell / Fatal Blow)
    09 - 12  : Corner Optimal Loops (B3,1 / B1,2 -> DB2 AMP -> J3 -> 2,4,3 -> BF3, Meterless 2,1 Loop & Corner Fatal Blow)
    13 - 17d : Krushing Blows (B2 Overhead KB, D2 KB), Raijin Quick-Charged Electric Current (DB4 AMP) & Brutalities (Deadly Current, Planted, Time To Die, Pushing Through, Brutal Bolt)
    18a - 18f: Instant Specials (Storm Cell DB2 AMP, Electric Fly BF3 AMP, Sparkport DU, Electric Burst DF2, Quick Charge DB3, Electric Current DB4 AMP)
    19a - 19d: Fatality 1 (Alternating Current, Mittel), Fatality 2 (Direct Current, Nah), Stage Fatality (Nah) & Friendship (Earthrealm's Got Talent, Mittel)
    20 - 23  : Die 4 staerksten kombinierten Super-Combos (Kombi A - D, P1)
- supercombos_p2/ -> P2-Versionen der 4 Super-Combos (Kombi A - D)
- Raiden_P1_8Slot_Kombi_MacroBlock.json    -> 8-Slot Backup-Block inkl. Kombi A, B, C & D
- Raiden_P1_8Slot_Standard_MacroBlock.json -> Klassischer 8-Slot Backup-Block (Thunder Wave / Storm Cell)
- Raiden_P1_6Slot_MacroBlock.json          -> Kompakter 6-Slot Backup-Block

Alle Timings sind exakte Vielfache von 16666 us (1 Frame = 16,666 ms) inkl. 2f-Neutralpuffer
und Doppel-Taps auf R1 (AMP) sowie L2+R2 (Fatal Blow).

Trigger-Belegung im 8-Slot Kombi-Block (useMacroTriggerButton: 1, macroType: 3 Hold to Repeat):
-----------------------------------------------------------------------------------------------
  Slot 1: Macro + B3 (4)   -> Raid B12 BnB P1   (B1,2 -> DB2 AMP -> Late J2 -> F4 -> BF3)
  Slot 2: Macro + B4 (8)   -> Raid B31 Low P1   (B3,1 -> DB2 AMP -> Late J2 -> F4 -> BF3)
  Slot 3: Macro + R1 (32)  -> Raid Corner 1B    (Corner: B3,1 -> DB2 AMP -> J3 -> 2,4,3 -> BF3)
  Slot 4: Macro + L1 (16)  -> Raid KombiA 2SC   (Nach B2 KB / J3: F4 -> DB2 AMP -> Late J2 -> F4 -> DB2 AMP -> J3 -> Air BF3)
  Slot 5: Macro + B1 (1)   -> Raid KombiB 2B+FB (B3,1 -> DB2 AMP -> Late J2 -> F4 -> DB2 AMP -> F4 -> Fatal Blow)
  Slot 6: Macro + B2 (2)   -> Raid KombiC Crnr2 (Corner 2-Bar: B3,1 -> DB2 AMP -> J3 -> F4 -> DB2 AMP -> F3 -> BF3)
  Slot 7: Macro + R2 (128) -> Raid KombiD EC+SC (Kustom Corner: F4 -> DB4 AMP [Quick Charged] -> F3 -> B1,2 -> DB2 AMP -> F3,2)
  Slot 8: Macro + L2 (64)  -> Raid Mid MaxFB    (B3,1 -> DB2 AMP -> Late J2 -> F4 -> Fatal Blow)

Trigger-Belegung im 6-Slot Block (Macro + Taste):
-------------------------------------------------
  Slot 1: B3 (4)   -> Raid B12 BnB P1
  Slot 2: B4 (8)   -> Raid B31 Low P1
  Slot 3: R1 (32)  -> Raid 7f 12 Punish
  Slot 4: B1 (1)   -> Raid Corner 1B
  Slot 5: B2 (2)   -> Raid KombiA 2SC
  Slot 6: R2 (128) -> Raid Mid MaxFB

Feintuning-Tipps:
-----------------
- Storm Cell (DB2 AMP) -> Late J2 -> F4: Der Late Jump-In 2 (J2) hebt den Gegner am Ende der
  Elektroschock-Animation hoch, damit F4 -> BF3 bzw. F4 -> DB2 AMP sicher greift. Falls J2 zu
  frueh oder zu spaet trifft, passe waitDuration beim zweiten R1 (566644 us = 34f) in
  2-Frame-Schritten (+/-33332 us) an.
- Corner 2,4,3 -> BF3 (Slot 3 / Datei 09 & 10): Falls 2,4,3 nach J3 etwas zu frueh kommt, erhoehe
  waitDuration bei J3 (299988 us = 18f) um +33332 us (+2 Frames).
- Variations-Hinweis: Alle Standard-Routen (01 - 14 & Kombi A - C) funktionieren direkt mit
  "Storm Cell" (DB2) + "Sparkport" (DU) (Thunder Wave / Kustom). Fuer Datei 15 & Kombi D wird
  zusaetzlich "Quick Charge" (DB3) + "Electric Current" (DB4) benoetigt (vorher DB3 aufladen!).

Import-Hinweis:
---------------
- Einzelne Combo: Inhalt einer Datei aus einzel_advanced/ kopieren und im GP2040-CE Web-Configurator
  (http://192.168.7.1) unter Add-Ons Configuration -> Input Macro -> [Slot] -> Advanced einfuegen.
- Backup-Block: In der exportierten .gp2040-Datei den bestehenden "macro"-Block ersetzen und mit
  aktiviertem "Add-Ons"-Haekchen wieder importieren.
- MK11 Einstellungen: Release Check AUS, Input Window Timing LANG, Krushing Blows gehalten AUS.
