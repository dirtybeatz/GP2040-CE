GP2040-CE - MK11 Jax Briggs (Alle P1 Combos + Kombi A-D, 16,666 ms = 1 Frame)
============================================================================

Inhalt:
-------
- einzel_advanced/
    01 - 08  : Standard-Midscreen-BnBs (F3,3 / 2,2 / B3 -> Ripped DB4 AMP -> Dash -> D1,2 -> Gotcha Grab DB1 [4x 1 Heat Builder] / Stiff Armed BF2 AMP / Double Heat Missile KB / Expert Grappler 2,2,1+3 & Midscreen Fatal Blow)
    09 - 12  : Corner Optimal Loops (F3,3 / B3 -> DB4 AMP -> 4 -> D1,2 -> Gotcha Grab / Double Heat Missile KB & Corner Max-Damage Fatal Blow)
    13 - 17d : Krushing Blows (Charged B2 KB Follow-up, D2 KB Follow-up), Fast 7f Punish (1,2), Quad Grab Full Chain & 5 Brutalities (Pounded, Rag Dolled, Stiff Armed AMP, Kombat Boots, Wasted)
    18a - 18f: Instant Specials (Ripped DB4 AMP, Gotcha Grab DB1 Heat, Stiff Armed BF2 AMP, Double Heat Missile BF3 -> 4, Heating Up DD3, Quad Grab DBF1)
    19a - 19d: Fatality 1 (Coming In Hot, Nah), Fatality 2 (Still Got It, Nah), Stage Fatality (Nah) & Friendship (Sexy Jax-A-Phone, Mittel)
    20 - 23  : Die 4 staerksten kombinierten Super-Combos (Kombi A - D, P1)
- supercombos_p2/ -> P2-Versionen der 4 Super-Combos (Kombi A - D)
- JaxBriggs_P1_8Slot_Kombi_MacroBlock.json    -> 8-Slot Backup-Block inkl. Kombi A, B, C & D
- JaxBriggs_P1_8Slot_Standard_MacroBlock.json -> Klassischer 8-Slot Backup-Block (Ripped / Gotcha / Quad Grab)
- JaxBriggs_P1_6Slot_MacroBlock.json          -> Kompakter 6-Slot Backup-Block

Alle Timings sind exakte Vielfache von 16666 us (1 Frame = 16,666 ms) inkl. 2f-Neutralpuffer
und Doppel-Taps auf R1 (AMP) sowie L2+R2 (Fatal Blow).

Trigger-Belegung im 8-Slot Kombi-Block (useMacroTriggerButton: 1, macroType: 3 Hold to Repeat):
-----------------------------------------------------------------------------------------------
  Slot 1: Macro + B3 (4)   -> Jax 1Bar Ripped P1 (F3,3 -> DB4 AMP -> Dash -> D1,2 -> Gotcha 4x 1)
  Slot 2: Macro + B4 (8)   -> Jax 8f 22 Punish   (2,2 -> DB4 AMP -> Dash -> D1,2 -> Gotcha 4x 1)
  Slot 3: Macro + R1 (32)  -> Jax Low B3 Ripped  (B3 -> DB4 AMP -> Dash -> D1,2 -> Gotcha 4x 1)
  Slot 4: Macro + L1 (16)  -> Jax KombiA 2KB HM  (Nach B2 KB: Dash -> 4 -> DB4 AMP -> Dash -> D1,2 -> BF3,4 Double Heat Missile KB)
  Slot 5: Macro + B1 (1)   -> Jax KombiB 2KB EG  (Nach B2 KB: Dash -> 4 -> DB4 AMP -> Dash -> 2,2,1+3 Major Force KB)
  Slot 6: Macro + B2 (2)   -> Jax KombiC 2KB QG  (Nach B2 KB: Dash -> D1,2 -> D1,2 -> Quad Grab Full Chain DBF1 -> 2 -> 4 -> 3)
  Slot 7: Macro + R2 (128) -> Jax KombiD KB+FB   (Nach B2 KB: Dash -> 4 -> DB4 AMP -> Dash -> D1,2 -> Fatal Blow)
  Slot 8: Macro + L2 (64)  -> Jax Corner 1Bar P1 (Corner: F3,3 -> DB4 AMP -> 4 -> D1,2 -> Gotcha 4x 1)

Trigger-Belegung im 6-Slot Block (Macro + Taste):
-------------------------------------------------
  Slot 1: B3 (4)   -> Jax 1Bar Ripped P1
  Slot 2: B4 (8)   -> Jax 8f 22 Punish
  Slot 3: R1 (32)  -> Jax Low B3 Ripped
  Slot 4: B1 (1)   -> Jax Corner 1Bar P1
  Slot 5: B2 (2)   -> Jax KombiA 2KB HM
  Slot 6: R2 (128) -> Jax KombiD KB+FB

Feintuning-Tipps:
-----------------
- Ripped (DB4 AMP) -> Dash -> D1,2: Die bewaehrten Timings aus dem Master-Paket wurden 1:1
  uebernommen (299988 us = 18f bis R1, 566644 us = 34f bis zum Dash). Bei leichtem Online-Delay
  einfach in 2-Frame-Schritten (+/-33332 us) nachjustieren.
- Gotcha Grab (DB1 -> 4x 1): Baut direkt maximale Arm-Hitze (Heat) auf. Mit Hold-to-Repeat
  kannst du vor dem letzten Schlag abbrechen oder voll durchziehen (inkl. Pounded Brutality).
- Variations-Hinweis:
  * "Ripped" (DB4) + "Expert Grappler" (2,2,1+3) + "Enhanced Outranked" / "Lethal Clap" deckt
    fast alle Routen inkl. Kombi A, B & D ab.
  * Fuer Datei 17a & Kombi C (22) wird "Quad Grab" (DBF1) ausgeruestet (ersetzt Gotcha Grab).

Import-Hinweis:
---------------
- Einzelne Combo: Inhalt einer Datei aus einzel_advanced/ kopieren und im GP2040-CE Web-Configurator
  (http://192.168.7.1) unter Add-Ons Configuration -> Input Macro -> [Slot] -> Advanced einfuegen.
- Backup-Block: In der exportierten .gp2040-Datei den bestehenden "macro"-Block ersetzen und mit
  aktiviertem "Add-Ons"-Haekchen wieder importieren.
- MK11 Einstellungen: Release Check AUS, Input Window Timing LANG, Krushing Blows gehalten AUS.
