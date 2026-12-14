GP2040-CE - MK11 GESAMT-MASTER-ARCHIV (ALLE 15 KAEMPFER, 100% 16666-us RASTER)
==============================================================================

Alle enthaltenen JSON-Makros (Einzel-Combos, P2-Super-Combos sowie alle 4-, 6-
und 8-Slot MacroBlocks) wurden vollstaendig geprueft und liegen strikt auf dem
exakten 60-FPS-Frame-Raster: 1 Frame = 16,666 ms (16666 us, mod 16666 == 0),
inklusive 2-Frame-Neutralpuffern (33332 us), showFrames = 1 sowie Online-Safe
Doppel-Taps auf Amplify (R1 = 32) und Fatal Blow (L2+R2 = 192).

Gesamtumfang: 15 MK11-Kaempfer | 636 Dateien (620 JSON-Makros, 10498 Input-Schritte)

Ordneruebersicht:
-----------------
  01_MK11_Scorpion_P1/       Scorpion          | 42 Dateien (34 P1 + 4 P2 + 3 MacroBlocks + README) |  708 Schritte
  02_MK11_Sub_Zero_P1/       Sub-Zero          | 42 Dateien (34 P1 + 4 P2 + 3 MacroBlocks + README) |  637 Schritte
  03_MK11_Kung_Lao_P1/       Kung Lao          | 42 Dateien (34 P1 + 4 P2 + 3 MacroBlocks + README) |  644 Schritte
  04_MK11_Jax_Briggs_P1/     Jax Briggs        | 42 Dateien (34 P1 + 4 P2 + 3 MacroBlocks + README) |  677 Schritte
  05_MK11_Johnny_Cage_P1/    Johnny Cage       | 47 Dateien (36 P1 + 4 P2 + 6 MacroBlocks + README) | 1145 Schritte
  06_MK11_Liu_Kang_P1/       Liu Kang          | 42 Dateien (34 P1 + 4 P2 + 3 MacroBlocks + README) |  606 Schritte
  07_MK11_Cassie_Cage_P1/    Cassie Cage       | 42 Dateien (34 P1 + 4 P2 + 3 MacroBlocks + README) |  667 Schritte
  08_MK11_Rambo_P1/          John Rambo        | 42 Dateien (34 P1 + 4 P2 + 3 MacroBlocks + README) |  659 Schritte
  09_MK11_Terminator_P1/     Terminator T-800  | 42 Dateien (34 P1 + 4 P2 + 3 MacroBlocks + README) |  646 Schritte
  10_MK11_Rain_P1/           Rain              | 42 Dateien (34 P1 + 4 P2 + 3 MacroBlocks + README) |  691 Schritte
  11_MK11_Raiden_P1/         Raiden            | 42 Dateien (34 P1 + 4 P2 + 3 MacroBlocks + README) |  630 Schritte
  12_MK11_Noob_Saibot_P1/    Noob Saibot       | 42 Dateien (34 P1 + 4 P2 + 3 MacroBlocks + README) |  774 Schritte
  13_MK11_Spawn_P1/          Spawn             | 42 Dateien (34 P1 + 4 P2 + 3 MacroBlocks + README) |  623 Schritte
  14_MK11_Fujin_P1/          Fujin             | 42 Dateien (34 P1 + 4 P2 + 3 MacroBlocks + README) |  616 Schritte
  15_MK11_Kabal_P1/          Kabal             | 42 Dateien (34 P1 + 4 P2 + 3 MacroBlocks + README) |  775 Schritte

Standard-Struktur pro Kaempfer-Ordner:
--------------------------------------
  - einzel_advanced/    : Midscreen-BnBs, Corner-Loops, Krushing Blows, 5 Brutalities,
                          6 Instant Specials, Fatalities, Stage Fatality, Friendship & Kombi A-D (P1)
  - supercombos_p2/     : Gespiegelte P2-Versionen der 4 staerksten Super-Combos (Kombi A-D)
  - *_8Slot_Kombi_MacroBlock.json    : 8-Slot Backup-Block inkl. Kombi A-D
  - *_8Slot_Standard_MacroBlock.json : Klassischer 8-Slot Backup-Block
  - *_6Slot_MacroBlock.json          : Kompakter 6-Slot Backup-Block
  - README.txt                       : Kaempfer-spezifische Belegung & Feintuning-Tipps

Import-Hinweis fuer GP2040-CE (http://192.168.7.1):
---------------------------------------------------
  1. Einzelne Combo: Inhalt einer JSON aus einzel_advanced/ kopieren und unter
     Add-Ons Configuration -> Input Macro -> [Slot] -> Advanced einfuegen.
  2. Backup-Block: In deiner exportierten .gp2040-Datei den "macro"-Block durch
     einen der MacroBlocks ersetzen und mit aktiviertem "Add-Ons"-Haekchen importieren.
  3. MK11 Einstellungen: Release Check AUS, Input Window Timing LANG, Krushing Blows gehalten AUS.
