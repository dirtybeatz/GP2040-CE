#ifndef _HARDCODED_MACROS_H_
#define _HARDCODED_MACROS_H_

#include <cstddef>
#include <cstdint>
#include "gamepad.h"
#include "pico/time.h"

namespace HardcodedMacros {

// ============================================================================
// KONFIGURATION: TRIGGER & VERHALTEN
// ============================================================================
// Select (S1) dient als Bank-Wechsel-Taste (On-Release) UND als Modifier.
// Combo 1 = Select + L1 | Combo 2 = Select + R1
constexpr uint32_t BANK_SWITCH_MODIFIER    = GAMEPAD_MASK_S1; // Select / Share
constexpr uint32_t COMBO_1_BUTTON          = GAMEPAD_MASK_L1; // L1
constexpr uint32_t COMBO_2_BUTTON          = GAMEPAD_MASK_R1; // R1

// Anzeigedauer des invertierten Wechselbanners in Zeile 0 (Millisekunden)
constexpr uint32_t OLED_BANNER_DURATION_MS = 2000U;

// Wird beim Patchen durch 03_apply_hardcoded_banks.py per Workflow-Option gesetzt.
// GP2040-CE System-Hotkeys (Start+Select+...) funktionieren weiterhin normal,
// da gamepad->hotkey() VOR diesem Modul ausgefuehrt wird.
constexpr bool SUPPRESS_SELECT_OUTPUT      = true;

// ============================================================================
// DATENSTRUKTUREN (liegen komplett im Flash-ROM, 0 Bytes EEPROM!)
// ============================================================================
struct MacroStep {
    uint32_t buttonMask;     // Bits 0..15 = Buttons, Bits 16..19 = D-Pad (U/D/L/R)
    uint32_t durationUs;     // Haltezeit in Mikrosekunden (50 ms = 50000)
    uint32_t waitDurationUs; // Pause danach in Mikrosekunden (50 ms = 50000)
};

struct MacroSequence {
    const char* name;
    const MacroStep* steps;
    size_t stepCount;
};

struct MacroBank {
    const char* name;
    const char* oledShortTag; // 8 Zeichen fuer Zeile 6, Spalte 13..20
    const char* oledBanner;   // 21 Zeichen fuer Vollbreiten-Banner Zeile 0 (invertiert)
    MacroSequence combo1;     // Select + L1
    MacroSequence combo2;     // Select + R1
};

// ============================================================================
// BANK 1: SCORPION (alle Timings auf runde 50 ms / 50000 us)
// ============================================================================
// Fatality 1 - You're Next (Left, Down, Down, B3)
static constexpr MacroStep BANK1_COMBO1_STEPS[] = {
    { 262144U, 50000U, 50000U }, // Left
    { 131072U, 50000U, 50000U }, // Down
    { 131072U, 50000U, 50000U }, // Down
    {      4U, 50000U,     0U }, // B3 (Square)
};

// Fatality 2 - Chain Reaction (Down, Right, Left, B4)
static constexpr MacroStep BANK1_COMBO2_STEPS[] = {
    { 131072U, 50000U, 50000U }, // Down
    { 524288U, 50000U, 50000U }, // Right
    { 262144U, 50000U, 50000U }, // Left
    {      8U, 50000U,     0U }, // B4 (Triangle)
};

// ============================================================================
// BANK 2: SUB-ZERO (alle Timings auf runde 50 ms / 50000 us)
// ============================================================================
// Fatality 1 - Ice-Cutioner (Left, Right, Left, B4)
static constexpr MacroStep BANK2_COMBO1_STEPS[] = {
    { 262144U, 50000U, 50000U }, // Left
    { 524288U, 50000U, 50000U }, // Right
    { 262144U, 50000U, 50000U }, // Left
    {      8U, 50000U,     0U }, // B4 (Triangle)
};

// Fatality 2 - Frozen in Time (Right, Down, Right, B2)
static constexpr MacroStep BANK2_COMBO2_STEPS[] = {
    { 524288U, 50000U, 50000U }, // Right
    { 131072U, 50000U, 50000U }, // Down
    { 524288U, 50000U, 50000U }, // Right
    {      2U, 50000U,     0U }, // B2 (Circle)
};

// ============================================================================
// BANK 3: LIU KANG (alle Timings auf runde 50 ms / 50000 us)
// ============================================================================
// Fatality 1 - Burn Out (Close, P1: Down, Left, Down, Right, B3)
static constexpr MacroStep BANK3_COMBO1_STEPS[] = {
    { 131072U, 50000U, 50000U }, // Down
    { 262144U, 50000U, 50000U }, // Left
    { 131072U, 50000U, 50000U }, // Down
    { 524288U, 50000U, 50000U }, // Right
    {      4U, 50000U,     0U }, // B3 (Square)
};

// Fatality 2 - Belly of the Beast (Mid, P1: Left, Down, Left, Right, B4)
static constexpr MacroStep BANK3_COMBO2_STEPS[] = {
    { 262144U, 50000U, 50000U }, // Left
    { 131072U, 50000U, 50000U }, // Down
    { 262144U, 50000U, 50000U }, // Left
    { 524288U, 50000U, 50000U }, // Right
    {      8U, 50000U,     0U }, // B4 (Triangle)
};

// ============================================================================
// BANKEN-TABELLE
// ============================================================================
static constexpr MacroBank BANKS[] = {
    {
        "Bank 1: Scorpion",
        "B1:SCORP",
        "  BANK 1: SCORPION   ",
        { "Fatality 1: You're Next",        BANK1_COMBO1_STEPS, sizeof(BANK1_COMBO1_STEPS) / sizeof(MacroStep) },
        { "Fatality 2: Chain Reaction",     BANK1_COMBO2_STEPS, sizeof(BANK1_COMBO2_STEPS) / sizeof(MacroStep) }
    },
    {
        "Bank 2: Sub-Zero",
        "B2:SUB-Z",
        "  BANK 2: SUB-ZERO   ",
        { "Fatality 1: Ice-Cutioner",       BANK2_COMBO1_STEPS, sizeof(BANK2_COMBO1_STEPS) / sizeof(MacroStep) },
        { "Fatality 2: Frozen in Time",     BANK2_COMBO2_STEPS, sizeof(BANK2_COMBO2_STEPS) / sizeof(MacroStep) }
    },
    {
        "Bank 3: Liu Kang",
        "B3:LIU-K",
        "  BANK 3: LIU KANG   ",
        { "Fatality 1: Burn Out",           BANK3_COMBO1_STEPS, sizeof(BANK3_COMBO1_STEPS) / sizeof(MacroStep) },
        { "Fatality 2: Belly of the Beast", BANK3_COMBO2_STEPS, sizeof(BANK3_COMBO2_STEPS) / sizeof(MacroStep) }
    }
};

static constexpr size_t NUM_BANKS = sizeof(BANKS) / sizeof(MacroBank);

// ============================================================================
// RUNTIME-STATUS (statisch in .bss -> Dual-Core-sicher ohne __cxa_guard!)
// ============================================================================
struct RuntimeState {
    // Core 0 schreibt, Core 1 (OLED) liest (32-Bit atomar auf Cortex-M0+)
    volatile uint32_t currentBank;      // 0 = Bank 1 (Scorpion)
    volatile uint32_t bannerUntilMs;    // Ablaufzeitpunkt fuer 2s-Wechselbanner
    volatile bool bannerActive;

    // Nur Core 0
    bool prevSelect;
    bool prevL1;
    bool prevR1;
    bool selectConsumed;

    bool isPlaying;
    const MacroSequence* activeSeq;
    size_t stepIndex;
    uint64_t stepStartUs;
};

template <typename T = void>
struct StateHolder {
    static RuntimeState instance;
};

template <typename T>
RuntimeState StateHolder<T>::instance{};

inline RuntimeState& state() {
    return StateHolder<>::instance;
}

inline uint32_t nowMs() {
    return static_cast<uint32_t>(time_us_64() / 1000ULL);
}

inline size_t getCurrentBankIndex() {
    return static_cast<size_t>(state().currentBank % NUM_BANKS);
}

inline const char* getCurrentBankName() {
    return BANKS[getCurrentBankIndex()].name;
}

inline const char* getCurrentBankShortTag() {
    return BANKS[getCurrentBankIndex()].oledShortTag;
}

// Wird von Core 1 (ButtonLayoutScreen::drawScreen) fuer Zeile 0 abgefragt
inline const char* getOledBanner() {
    const RuntimeState& s = state();
    if (!s.bannerActive) {
        return nullptr;
    }
    const uint32_t curMs = nowMs();
    if (static_cast<int32_t>(s.bannerUntilMs - curMs) > 0) {
        const size_t bankIdx = static_cast<size_t>(s.currentBank % NUM_BANKS);
        return BANKS[bankIdx].oledBanner;
    }
    return nullptr;
}

inline void startSequence(const MacroSequence* seq, uint64_t nowUs) {
    if (seq == nullptr || seq->stepCount == 0) {
        return;
    }
    RuntimeState& s = state();
    s.isPlaying = true;
    s.activeSeq = seq;
    s.stepIndex = 0;
    s.stepStartUs = nowUs;
}

inline void process(Gamepad* gamepad) {
    if (gamepad == nullptr) {
        return;
    }

    RuntimeState& s = state();
    const uint64_t nowUs = time_us_64();
    const uint32_t curMs = static_cast<uint32_t>(nowUs / 1000ULL);
    const uint32_t rawButtons = gamepad->state.buttons;

    // Abgelaufenes 2-Sekunden-Banner auf Core 0 sauber beenden
    if (s.bannerActive && static_cast<int32_t>(s.bannerUntilMs - curMs) <= 0) {
        s.bannerActive = false;
    }

    const bool selectNow = (rawButtons & BANK_SWITCH_MODIFIER) != 0;
    const bool l1Now     = (rawButtons & COMBO_1_BUTTON) != 0;
    const bool r1Now     = (rawButtons & COMBO_2_BUTTON) != 0;
    // Blockiert Bankwechsel auch bei D-Pad/Profilwechsel-Hotkeys (z. B. Start+Select+Richtung)
    const bool otherNow  =
        ((rawButtons & ~(BANK_SWITCH_MODIFIER | COMBO_1_BUTTON | COMBO_2_BUTTON)) != 0) ||
        (gamepad->state.dpad != 0);

    const bool selectPressed  = selectNow && !s.prevSelect;
    const bool selectReleased = !selectNow && s.prevSelect;
    const bool l1Pressed      = l1Now && !s.prevL1;
    const bool r1Pressed      = r1Now && !s.prevR1;

    const size_t bankIdx = static_cast<size_t>(s.currentBank % NUM_BANKS);

    // 1. Select gedrueckt: Bank-Wechsel vorbereiten oder gleichzeitigen Combo-Trigger erkennen
    if (selectPressed) {
        s.selectConsumed = false;
        if (otherNow) {
            s.selectConsumed = true;
        } else if (!s.isPlaying && l1Now) {
            s.selectConsumed = true;
            startSequence(&BANKS[bankIdx].combo1, nowUs);
        } else if (!s.isPlaying && r1Now) {
            s.selectConsumed = true;
            startSequence(&BANKS[bankIdx].combo2, nowUs);
        }
    }

    // 2. Waehrend Select gehalten wird: L1/R1 startet Combo; andere Tasten/D-Pad blockieren Bankwechsel
    if (selectNow) {
        if (otherNow) {
            s.selectConsumed = true;
        } else if (!s.isPlaying && l1Pressed) {
            s.selectConsumed = true;
            startSequence(&BANKS[bankIdx].combo1, nowUs);
        } else if (!s.isPlaying && r1Pressed) {
            s.selectConsumed = true;
            startSequence(&BANKS[bankIdx].combo2, nowUs);
        }
    }

    // 3. On-Release-Logik: Select ohne Combo/Hotkey losgelassen -> naechste Bank + 2s-Banner
    if (selectReleased && !s.selectConsumed) {
        s.currentBank = static_cast<uint32_t>((bankIdx + 1U) % NUM_BANKS);
        s.bannerUntilMs = curMs + OLED_BANNER_DURATION_MS;
        s.bannerActive = true;
    }

    s.prevSelect = selectNow;
    s.prevL1     = l1Now;
    s.prevR1     = r1Now;

    // 4. Trigger-Tasten unterdruecken, damit PS4 Share / L1 / R1 nicht ins Spiel leaken
    if (SUPPRESS_SELECT_OUTPUT) {
        gamepad->state.buttons &= ~BANK_SWITCH_MODIFIER;
    }
    if (selectNow) {
        gamepad->state.buttons &= ~(COMBO_1_BUTTON | COMBO_2_BUTTON);
    }

    // 5. Aktives Makro zeitgenau abspielen (exklusiv, damit kein Fehleingang stoert)
    if (s.isPlaying && s.activeSeq != nullptr) {
        uint64_t elapsedUs = nowUs - s.stepStartUs;

        while (s.isPlaying) {
            const MacroStep& step = s.activeSeq->steps[s.stepIndex];
            const uint64_t totalStepUs =
                static_cast<uint64_t>(step.durationUs) + static_cast<uint64_t>(step.waitDurationUs);

            if (elapsedUs >= totalStepUs) {
                elapsedUs -= totalStepUs;
                s.stepStartUs += totalStepUs;
                s.stepIndex++;
                if (s.stepIndex >= s.activeSeq->stepCount) {
                    s.isPlaying = false;
                    s.activeSeq = nullptr;
                    break;
                }
            } else {
                break;
            }
        }

        if (s.isPlaying && s.activeSeq != nullptr) {
            const MacroStep& step = s.activeSeq->steps[s.stepIndex];
            gamepad->state.dpad    = 0;
            gamepad->state.buttons = 0;

            if (elapsedUs < step.durationUs) {
                gamepad->state.buttons = static_cast<uint32_t>(step.buttonMask & 0xFFFFU);
                gamepad->state.dpad    = static_cast<uint8_t>((step.buttonMask >> 16) & 0x0FU);
            }
        }
    }
}

} // namespace HardcodedMacros

#endif // _HARDCODED_MACROS_H_
