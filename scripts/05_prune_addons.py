                "class": "SNESpadInput",
                "tokens": ["snesOptions", "has_snesOptions"],
                "types": ["SNESOptions"],
            },
        ),
        (
            "PRUNE_ROTARY",
            {
                "label": "Rotary Encoder",
                "proto_field": "rotaryOptions",
                "cmake_src": "src/addons/rotaryencoder.cpp",
                "header": "rotaryencoder.h",
                "class": "RotaryEncoderInput",
                "tokens": ["rotaryOptions", "has_rotaryOptions"],
                "types": ["RotaryOptions"],
            },
        ),
        (
            "PRUNE_BUZZER",
            {
                "label": "Buzzer Speaker",
                "proto_field": "buzzerOptions",
                "cmake_src": "src/addons/buzzerspeaker.cpp",
                "header": "buzzerspeaker.h",
                "class": "BuzzerSpeakerAddon",
                "tokens": ["buzzerOptions", "has_buzzerOptions"],
                "types": ["BuzzerOptions"],
            },
        ),
    ]

    for env_key, cfg in strip_targets:
        if env_enabled(env_key):
            full_strip_addon(cfg)
            any_action = True

    if not any_action:
        print("Keine Patch-05-Optionen aktiviert – Quellen bleiben unverändert.")
    else:
        print("=== Patch 05 erfolgreich angewendet ===")


if __name__ == "__main__":
    main()
