#!/usr/bin/env python3
"""
patch_ble_wifi.py - Automatisierter BLE HID-over-GATT Gamepad-Patch (BTstack, ohne WLAN)
fuer GP2040-CE auf dem Raspberry Pi Pico 2 W (RP2350 / CYW43439).

Aufgaben (alle Schritte sind idempotent):
  1. Erzeugt configs/Pico2W/btstack_config.h (BLE Peripheral, Secure Connections, ATT-DB).
  2. Erzeugt configs/Pico2W/controller.gatt (GAP Gamepad, Battery, Device Info, HIDS 0x1812).
  3. Erzeugt das Core-1-Add-on Pico2WBleWifiAddon (.h/.cpp) als vollstaendiges BLE-HID-Gamepad
     mit GP2040-CE-State-Anbindung, Pairing-Reset-Kombo (S1+S2+L1+R1), Onboard-LED-Status
     sowie OLED-Status-API und registriert es in src/gp2040aux.cpp.
  4. Patcht optional src/display/ui/screens/ButtonLayoutScreen.cpp fuer ein 8x8-Pixel-Bluetooth-Icon
     oben rechts (x=120, y=0) und das Pairing-Reset-Popup auf dem 128x64-OLED.
  5. Fuegt den CMake-Block fuer CYW43 (pico_cyw43_arch_none, CYW43_LWIP=0 ohne WLAN-Stack) +
     BTstack inkl. sicherem Flash-Offset (Standard: 0x3EE000) in CMakeLists.txt ein.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

CMAKE_MARKER_START = "# === PICO2W_BLE_WIFI_PATCH_START ==="
CMAKE_MARKER_END = "# === PICO2W_BLE_WIFI_PATCH_END ==="
CPP_INC_START = "// === PICO2W_BLE_WIFI_INC_START ==="
CPP_INC_END = "// === PICO2W_BLE_WIFI_INC_END ==="
CPP_REG_START = "// === PICO2W_BLE_WIFI_REG_START ==="
CPP_REG_END = "// === PICO2W_BLE_WIFI_REG_END ==="
OLED_INC_START = "// === PICO2W_BLE_OLED_INC_START ==="
OLED_INC_END = "// === PICO2W_BLE_OLED_INC_END ==="
OLED_DRAW_START = "// === PICO2W_BLE_OLED_DRAW_START ==="
OLED_DRAW_END = "// === PICO2W_BLE_OLED_DRAW_END ==="

BTSTACK_CONFIG_TEMPLATE = """#ifndef _PICO_BTSTACK_BTSTACK_CONFIG_H
#define _PICO_BTSTACK_BTSTACK_CONFIG_H

// Logging (INFO/HEXDUMP fuer geringe Input-Latenz deaktiviert lassen)
#define ENABLE_LOG_ERROR
// #define ENABLE_LOG_INFO
// #define ENABLE_PRINTF_HEXDUMP

// BLE-Features (Standard fuer HID-over-GATT Gamepad)
#ifdef ENABLE_BLE
#define ENABLE_LE_PERIPHERAL
#define ENABLE_LE_SECURE_CONNECTIONS
#define ENABLE_LE_DATA_LENGTH_EXTENSION
// #define ENABLE_LE_CENTRAL
#endif

// Optionale Classic-Features (nur bei -DBT_MODE=classic oder both aktiv)
#ifdef ENABLE_CLASSIC
#define ENABLE_L2CAP_ENHANCED_RETRANSMISSION_MODE
#endif

#if defined(ENABLE_CLASSIC) && defined(ENABLE_BLE)
#define ENABLE_CROSS_TRANSPORT_KEY_DERIVATION
#endif

// Puffer- und Paketgroessen (im reinen BLE-Modus RAM-sparend dimensioniert)
#define HCI_OUTGOING_PRE_BUFFER_SIZE 4
#ifdef ENABLE_CLASSIC
#define HCI_ACL_PAYLOAD_SIZE (1691 + 4)
#define HCI_HOST_ACL_PACKET_LEN 1024
#else
#define HCI_ACL_PAYLOAD_SIZE (255 + 4)
#define HCI_HOST_ACL_PACKET_LEN 255
#endif
#define HCI_ACL_CHUNK_SIZE_ALIGNMENT 4

// Statische Verbindungslimits (kein malloc)
#define MAX_NR_HCI_CONNECTIONS 2
#define MAX_NR_L2CAP_SERVICES 4
#define MAX_NR_L2CAP_CHANNELS 4

#ifdef ENABLE_LE_CENTRAL
#define MAX_NR_GATT_CLIENTS 1
#else
#define MAX_NR_GATT_CLIENTS 0
#endif

#define MAX_NR_SM_LOOKUP_ENTRIES 3
#define MAX_NR_WHITELIST_ENTRIES 16
#define MAX_NR_LE_DEVICE_DB_ENTRIES 16

#ifdef ENABLE_CLASSIC
#define MAX_NR_RFCOMM_MULTIPLEXERS 1
#define MAX_NR_RFCOMM_SERVICES 1
#define MAX_NR_RFCOMM_CHANNELS 1
#define MAX_NR_BTSTACK_LINK_KEY_DB_MEMORY_ENTRIES 2
#define MAX_NR_SERVICE_RECORD_ITEMS 4
#define MAX_NR_BNEP_SERVICES 0
#define MAX_NR_BNEP_CHANNELS 0
#define MAX_NR_HFP_CONNECTIONS 0
#define MAX_NR_AVDTP_CONNECTIONS 0
#define MAX_NR_AVDTP_STREAM_ENDPOINTS 0
#define MAX_NR_AVRCP_CONNECTIONS 0
#define NVM_NUM_LINK_KEYS 16
#endif

// CYW43 HCI Flow-Control
#define MAX_NR_CONTROLLER_ACL_BUFFERS 3
#define MAX_NR_CONTROLLER_SCO_PACKETS 3
#define ENABLE_HCI_CONTROLLER_TO_HOST_FLOW_CONTROL
#define HCI_HOST_ACL_PACKET_NUM 3
#define HCI_HOST_SCO_PACKET_LEN 120
#define HCI_HOST_SCO_PACKET_NUM 3

// Persistente Pairing-Datenbank (TLV ueber pico_flash_bank)
#define NVM_NUM_DEVICE_DB_ENTRIES 16

// Feste Groesse fuer die GATT/ATT-Datenbank (inkl. Battery + Device Info + HIDS)
#define MAX_ATT_DB_SIZE 1024

// Pico-SDK HAL & Krypto (erforderlich fuer BLE Secure Connections)
#define HAVE_EMBEDDED_TIME_MS
#define HAVE_ASSERT
#define HCI_RESET_RESEND_TIMEOUT_MS 1000
#define ENABLE_SOFTWARE_AES128
#define ENABLE_MICRO_ECC_FOR_LE_SECURE_CONNECTIONS

#endif // _PICO_BTSTACK_BTSTACK_CONFIG_H
"""


def build_gatt_content(device_name: str) -> str:
    safe_name = device_name.replace('"', "").strip() or "GP2040-Pico2W"
    return f"""// BLE HID-over-GATT Gamepad-Profil fuer Pico 2 W (BTstack compile_gatt.py)
PRIMARY_SERVICE, GAP_SERVICE
CHARACTERISTIC, GAP_DEVICE_NAME, READ, "{safe_name}"
// GAP Appearance: 0x03C4 (HID Gamepad, Little Endian)
CHARACTERISTIC, GAP_APPEARANCE, READ, C4 03

PRIMARY_SERVICE, GATT_SERVICE
CHARACTERISTIC, GATT_DATABASE_HASH, READ,

// Standard-Services fuer HOGP (HID over GATT Profile)
#import <battery_service.gatt>
#import <device_information_service.gatt>
#import <hids.gatt>
"""


def build_addon_header(
    has_preprocess: bool, has_postprocess: bool, has_reinit: bool
) -> str:
    optional_methods: list[str] = []
    if has_preprocess:
        optional_methods.append("    virtual void preprocess() override {}")
    if has_postprocess:
        optional_methods.append("    virtual void postprocess(bool sent) override { (void)sent; }")
    if has_reinit:
        optional_methods.append("    virtual void reinit() override {}")
    opt_block = "\n" + "\n".join(optional_methods) if optional_methods else ""

    return f"""#ifndef _PICO2W_BLE_WIFI_ADDON_H_
#define _PICO2W_BLE_WIFI_ADDON_H_

#include <cstdint>
#include <string>
#include "gpaddon.h"

#define Pico2WBleWifiName "Pico2WBleWifi"

enum class Pico2WBleStatus : uint8_t {{
    OFF = 0,
    ADVERTISING = 1,
    CONNECTING = 2,
    CONNECTED = 3,
    RESET_HOLD = 4,
    RESET_DONE = 5
}};

// Lock-freie Status-Abfrage fuer OLED-Overlays (Core 1)
Pico2WBleStatus pico2w_ble_get_status();
uint8_t pico2w_ble_get_reset_progress();

class Pico2WBleWifiAddon : public GPAddon {{
public:
    virtual bool available() override;
    virtual void setup() override;
    virtual void process() override;{opt_block}
    virtual std::string name() override {{ return Pico2WBleWifiName; }}

private:
    bool cyw43Ready = false;
    bool ledInitialized = false;
    bool lastLedState = false;
    uint32_t resetHoldStartMs = 0;
    bool resetTriggeredDuringHold = false;
    uint32_t resetConfirmUntilMs = 0;

    void setupBluetooth();
    void updateStatusLed(uint32_t nowMs, bool holdingReset);
}};

#endif // _PICO2W_BLE_WIFI_ADDON_H_
"""


def build_addon_cpp(device_name: str, reset_hold_ms: int) -> str:
    safe_name = device_name.replace("\\", "\\\\").replace('"', '\\"').strip() or "GP2040-Pico2W"
    return f"""#include "addons/pico2w_ble_wifi.h"

#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstring>

#include "gamepad.h"
#include "pico/time.h"
#include "storagemanager.h"

#ifdef PICO_CYW43_SUPPORTED
#include "pico/async_context.h"
#include "pico/cyw43_arch.h"
#endif

#if defined(PICO_CYW43_SUPPORTED) && defined(CYW43_ENABLE_BLUETOOTH) && (CYW43_ENABLE_BLUETOOTH == 1)
#include "btstack.h"
#if defined(ENABLE_BLE)
#include "ble/le_device_db.h"
#include "ble/gatt-service/battery_service_server.h"
#include "ble/gatt-service/device_information_service_server.h"
#include "ble/gatt-service/hids_device.h"
#if defined(__has_include)
#if __has_include("controller.h")
#include "controller.h"
#define PICO2W_HAVE_GATT_DB 1
#endif
#endif
#endif
#endif

namespace {{

constexpr const char* BLE_DEVICE_NAME = "{safe_name}";

// Pairing-Reset: S1 + S2 + L1 + R1 gedrueckt halten
constexpr uint32_t BLE_RESET_COMBO_MASK =
    GAMEPAD_MASK_S1 | GAMEPAD_MASK_S2 | GAMEPAD_MASK_L1 | GAMEPAD_MASK_R1;
constexpr uint32_t BLE_RESET_HOLD_MS = {reset_hold_ms}u;
constexpr uint32_t BLE_RESET_VISUAL_DELAY_MS = 350u;
constexpr uint32_t BLE_RESET_CONFIRM_MS = 1600u;

std::atomic<uint8_t> oledBleStatus{{static_cast<uint8_t>(Pico2WBleStatus::OFF)}};
std::atomic<uint8_t> oledResetProgress{{0u}};

#if defined(PICO_CYW43_SUPPORTED) && defined(CYW43_ENABLE_BLUETOOTH) && (CYW43_ENABLE_BLUETOOTH == 1) && defined(ENABLE_BLE)

// 9-Byte BLE-HID-Gamepad-Report (Report ID 1 wird ueber GATT Report Reference zugeordnet)
struct __attribute__((packed)) BleGamepadReport {{
    uint16_t buttons; // 16 digitale Buttons
    uint8_t hat;      // Bits 0..3: D-Pad Hat (0..7, 8=Neutral), Bits 4..7: Padding
    uint8_t lx;       // Linker Stick X (0..255, Mitte 128)
    uint8_t ly;       // Linker Stick Y (0..255, Mitte 128)
    uint8_t rx;       // Rechter Stick X (0..255, Mitte 128)
    uint8_t ry;       // Rechter Stick Y (0..255, Mitte 128)
    uint8_t lt;       // Linker Trigger (0..255)
    uint8_t rt;       // Rechter Trigger (0..255)
}};

static_assert(sizeof(BleGamepadReport) == 9, "BleGamepadReport muss exakt 9 Bytes gross sein");

// Standard USB/BLE HID Gamepad Report Descriptor (Report ID 1 -> passend zu BTstack hids.gatt)
const uint8_t HID_GAMEPAD_REPORT_DESC[] = {{
    0x05, 0x01,       // Usage Page (Generic Desktop Controls)
    0x09, 0x05,       // Usage (Game Pad)
    0xA1, 0x01,       // Collection (Application)
    0x85, 0x01,       //   Report ID (1)

    // 16 Buttons (2 Bytes)
    0x05, 0x09,       //   Usage Page (Button)
    0x19, 0x01,       //   Usage Minimum (Button 1)
    0x29, 0x10,       //   Usage Maximum (Button 16)
    0x15, 0x00,       //   Logical Minimum (0)
    0x25, 0x01,       //   Logical Maximum (1)
    0x75, 0x01,       //   Report Size (1)
    0x95, 0x10,       //   Report Count (16)
    0x81, 0x02,       //   Input (Data, Var, Abs)

    // D-Pad Hat Switch (4 Bits) + 4 Bits Padding (1 Byte)
    0x05, 0x01,       //   Usage Page (Generic Desktop Controls)
    0x09, 0x39,       //   Usage (Hat switch)
    0x15, 0x00,       //   Logical Minimum (0)
    0x25, 0x07,       //   Logical Maximum (7)
    0x35, 0x00,       //   Physical Minimum (0)
    0x46, 0x3B, 0x01, //   Physical Maximum (315)
    0x65, 0x14,       //   Unit (Eng Rot: Angular Pos)
    0x75, 0x04,       //   Report Size (4)
    0x95, 0x01,       //   Report Count (1)
    0x81, 0x42,       //   Input (Data, Var, Abs, Null State)
    0x75, 0x04,       //   Report Size (4)
    0x95, 0x01,       //   Report Count (1)
    0x81, 0x01,       //   Input (Const, Array, Abs)

    // 4 Analog-Achsen: X, Y, Z (RX), Rz (RY) (4 Bytes)
    0x65, 0x00,       //   Unit (None)
    0x05, 0x01,       //   Usage Page (Generic Desktop Controls)
    0x09, 0x30,       //   Usage (X)
    0x09, 0x31,       //   Usage (Y)
    0x09, 0x32,       //   Usage (Z)
    0x09, 0x35,       //   Usage (Rz)
    0x15, 0x00,       //   Logical Minimum (0)
    0x26, 0xFF, 0x00, //   Logical Maximum (255)
    0x35, 0x00,       //   Physical Minimum (0)
    0x46, 0xFF, 0x00, //   Physical Maximum (255)
    0x75, 0x08,       //   Report Size (8)
    0x95, 0x04,       //   Report Count (4)
    0x81, 0x02,       //   Input (Data, Var, Abs)

    // 2 Analog-Trigger: Brake (LT) & Accelerator (RT) (2 Bytes)
    0x05, 0x02,       //   Usage Page (Simulation Controls)
    0x09, 0xC5,       //   Usage (Brake)
    0x09, 0xC4,       //   Usage (Accelerator)
    0x15, 0x00,       //   Logical Minimum (0)
    0x26, 0xFF, 0x00, //   Logical Maximum (255)
    0x75, 0x08,       //   Report Size (8)
    0x95, 0x02,       //   Report Count (2)
    0x81, 0x02,       //   Input (Data, Var, Abs)

    0xC0              // End Collection
}};

btstack_packet_callback_registration_t hciCallbackReg;
btstack_packet_callback_registration_t smCallbackReg;

uint8_t bleAdvData[31] = {{0}};
uint8_t bleAdvDataLen = 0;

hci_con_handle_t activeConHandle = HCI_CON_HANDLE_INVALID;
hci_con_handle_t hidConHandle = HCI_CON_HANDLE_INVALID;

volatile bool bleStackReady = false;
volatile bool bleConnected = false;
volatile bool hidNotifyEnabled = false;

bool sendInFlight = false;
bool reportDirty = false;

BleGamepadReport activeReport = {{0, 8, 128, 128, 128, 128, 0, 0}};
BleGamepadReport lastCoreReport = {{0, 8, 128, 128, 128, 128, 0, 0}};

uint8_t mapDpadToHat(uint8_t dpad) {{
    const bool up = (dpad & GAMEPAD_MASK_UP) != 0;
    const bool down = (dpad & GAMEPAD_MASK_DOWN) != 0;
    const bool left = (dpad & GAMEPAD_MASK_LEFT) != 0;
    const bool right = (dpad & GAMEPAD_MASK_RIGHT) != 0;

    if (up && right) return 1;
    if (down && right) return 3;
    if (down && left) return 5;
    if (up && left) return 7;
    if (up) return 0;
    if (right) return 2;
    if (down) return 4;
    if (left) return 6;
    return 8; // Neutral (Null State)
}}

BleGamepadReport buildReportFromGamepad(const GamepadState& state) {{
    BleGamepadReport r = {{0, 8, 128, 128, 128, 128, 0, 0}};

    uint16_t btns = 0;
    if (state.buttons & GAMEPAD_MASK_B1) btns |= (1u << 0);
    if (state.buttons & GAMEPAD_MASK_B2) btns |= (1u << 1);
    if (state.buttons & GAMEPAD_MASK_B3) btns |= (1u << 2);
    if (state.buttons & GAMEPAD_MASK_B4) btns |= (1u << 3);
    if (state.buttons & GAMEPAD_MASK_L1) btns |= (1u << 4);
    if (state.buttons & GAMEPAD_MASK_R1) btns |= (1u << 5);
    if (state.buttons & GAMEPAD_MASK_L2) btns |= (1u << 6);
    if (state.buttons & GAMEPAD_MASK_R2) btns |= (1u << 7);
    if (state.buttons & GAMEPAD_MASK_S1) btns |= (1u << 8);
    if (state.buttons & GAMEPAD_MASK_S2) btns |= (1u << 9);
    if (state.buttons & GAMEPAD_MASK_L3) btns |= (1u << 10);
    if (state.buttons & GAMEPAD_MASK_R3) btns |= (1u << 11);
    if (state.buttons & GAMEPAD_MASK_A1) btns |= (1u << 12);
    if (state.buttons & GAMEPAD_MASK_A2) btns |= (1u << 13);
#ifdef GAMEPAD_MASK_A3
    if (state.buttons & GAMEPAD_MASK_A3) btns |= (1u << 14);
#endif
#ifdef GAMEPAD_MASK_A4
    if (state.buttons & GAMEPAD_MASK_A4) btns |= (1u << 15);
#endif

    r.buttons = btns;
    r.hat = mapDpadToHat(state.dpad);
    r.lx = static_cast<uint8_t>(state.lx >> 8);
    r.ly = static_cast<uint8_t>(state.ly >> 8);
    r.rx = static_cast<uint8_t>(state.rx >> 8);
    r.ry = static_cast<uint8_t>(state.ry >> 8);
    r.lt = (state.lt > 0) ? state.lt : ((state.buttons & GAMEPAD_MASK_L2) ? 0xFF : 0x00);
    r.rt = (state.rt > 0) ? state.rt : ((state.buttons & GAMEPAD_MASK_R2) ? 0xFF : 0x00);
    return r;
}}

void buildBleAdvData() {{
    uint8_t idx = 0;

    // 1. Flags: LE General Discoverable (0x02) + BR/EDR Not Supported (0x04)
    bleAdvData[idx++] = 0x02;
    bleAdvData[idx++] = BLUETOOTH_DATA_TYPE_FLAGS;
    bleAdvData[idx++] = 0x06;

    // 2. Appearance: Gamepad (0x03C4)
    bleAdvData[idx++] = 0x03;
    bleAdvData[idx++] = BLUETOOTH_DATA_TYPE_APPEARANCE;
    bleAdvData[idx++] = 0xC4;
    bleAdvData[idx++] = 0x03;

    // 3. 16-Bit Service UUID: HID Service (0x1812)
    bleAdvData[idx++] = 0x03;
    bleAdvData[idx++] = BLUETOOTH_DATA_TYPE_COMPLETE_LIST_OF_16_BIT_SERVICE_CLASS_UUIDS;
    bleAdvData[idx++] = 0x12;
    bleAdvData[idx++] = 0x18;

    // 4. Complete Local Name (restliche Bytes bis max. 31 Bytes Legacy Advertising)
    const size_t rawLen = std::strlen(BLE_DEVICE_NAME);
    const size_t maxNameLen = (sizeof(bleAdvData) > static_cast<size_t>(idx + 2))
                                  ? (sizeof(bleAdvData) - idx - 2)
                                  : 0;
    const uint8_t nameLen = static_cast<uint8_t>(std::min<size_t>(rawLen, maxNameLen));

    if (nameLen > 0) {{
        bleAdvData[idx++] = static_cast<uint8_t>(nameLen + 1);
        bleAdvData[idx++] = BLUETOOTH_DATA_TYPE_COMPLETE_LOCAL_NAME;
        std::memcpy(&bleAdvData[idx], BLE_DEVICE_NAME, nameLen);
        idx = static_cast<uint8_t>(idx + nameLen);
    }}

    bleAdvDataLen = idx;
}}

void startBleAdvertising() {{
    uint16_t advIntMin = 0x0030; // 30 ms fuer schnelle Erkennung
    uint16_t advIntMax = 0x0060; // 60 ms
    uint8_t advType = 0;         // ADV_IND (connectable undirected)
    bd_addr_t nullAddr = {{0}};

    gap_advertisements_set_params(advIntMin, advIntMax, advType, 0, nullAddr, 0x07, 0x00);
    gap_advertisements_set_data(bleAdvDataLen, bleAdvData);
    gap_advertisements_enable(1);
}}

// Muss unter gehaltenem cyw43_arch_async_context-Lock aufgerufen werden
void clearAllBlePairingsLocked() {{
    if (activeConHandle != HCI_CON_HANDLE_INVALID) {{
        gap_disconnect(activeConHandle);
    }} else if (hidConHandle != HCI_CON_HANDLE_INVALID) {{
        gap_disconnect(hidConHandle);
    }}

    activeConHandle = HCI_CON_HANDLE_INVALID;
    hidConHandle = HCI_CON_HANDLE_INVALID;
    bleConnected = false;
    hidNotifyEnabled = false;
    sendInFlight = false;
    reportDirty = false;

    gap_advertisements_enable(0);

    // Alle LE-Bonding-Eintraege ueber die gesamte TLV-DB entfernen
    const int maxEntries = le_device_db_max_count();
    for (int i = 0; i < maxEntries; ++i) {{
        int addrType = BD_ADDR_TYPE_UNKNOWN;
        bd_addr_t addr = {{0}};
        sm_key_t irk = {{0}};
        le_device_db_info(i, &addrType, addr, irk);
        if (addrType != BD_ADDR_TYPE_UNKNOWN) {{
            le_device_db_remove(i);
        }}
    }}

#ifdef ENABLE_CLASSIC
    gap_delete_all_link_keys();
#endif

    if (bleStackReady) {{
        startBleAdvertising();
    }}
}}

void hciPacketHandler(uint8_t packetType, uint16_t channel, uint8_t* packet, uint16_t size) {{
    (void)channel;
    (void)size;
    if (packetType != HCI_EVENT_PACKET) {{
        return;
    }}

    switch (hci_event_packet_get_type(packet)) {{
        case BTSTACK_EVENT_STATE:
            if (btstack_event_state_get_state(packet) == HCI_STATE_WORKING) {{
                bleStackReady = true;
                startBleAdvertising();
            }}
            break;

        case HCI_EVENT_LE_META:
            if (hci_event_le_meta_get_subevent_code(packet) == HCI_SUBEVENT_LE_CONNECTION_COMPLETE) {{
                if (hci_subevent_le_connection_complete_get_status(packet) == ERROR_CODE_SUCCESS) {{
                    activeConHandle = hci_subevent_le_connection_complete_get_connection_handle(packet);
                    bleConnected = true;
                }}
            }}
            break;

        case HCI_EVENT_DISCONNECTION_COMPLETE:
            activeConHandle = HCI_CON_HANDLE_INVALID;
            hidConHandle = HCI_CON_HANDLE_INVALID;
            bleConnected = false;
            hidNotifyEnabled = false;
            sendInFlight = false;
            reportDirty = false;
            if (bleStackReady) {{
                startBleAdvertising();
            }}
            break;

        default:
            break;
    }}
}}

void smPacketHandler(uint8_t packetType, uint16_t channel, uint8_t* packet, uint16_t size) {{
    (void)channel;
    (void)size;
    if (packetType != HCI_EVENT_PACKET) {{
        return;
    }}

    switch (hci_event_packet_get_type(packet)) {{
        case SM_EVENT_JUST_WORKS_REQUEST:
            sm_just_works_confirm(sm_event_just_works_request_get_handle(packet));
            break;
        default:
            break;
    }}
}}

void hidsPacketHandler(uint8_t packetType, uint16_t channel, uint8_t* packet, uint16_t size) {{
    (void)channel;
    (void)size;
    if (packetType != HCI_EVENT_PACKET) {{
        return;
    }}
    if (hci_event_packet_get_type(packet) != HCI_EVENT_HIDS_META) {{
        return;
    }}

    switch (hci_event_hids_meta_get_subevent_code(packet)) {{
        case HIDS_SUBEVENT_INPUT_REPORT_ENABLE:
            hidConHandle = hids_subevent_input_report_enable_get_con_handle(packet);
            if (hidConHandle != HCI_CON_HANDLE_INVALID) {{
                activeConHandle = hidConHandle;
                bleConnected = true;
            }}
            hidNotifyEnabled = (hids_subevent_input_report_enable_get_enable(packet) != 0);
            sendInFlight = false;
            if (hidNotifyEnabled && hidConHandle != HCI_CON_HANDLE_INVALID) {{
                // Kurzes BLE-Intervall anfragen (7,5 ms - 15 ms) fuer geringe Input-Latenz
                gap_request_connection_parameter_update(hidConHandle, 6, 12, 0, 200);
                reportDirty = true;
                sendInFlight = true;
                hids_device_request_can_send_now_event(hidConHandle);
            }}
            break;

        case HIDS_SUBEVENT_CAN_SEND_NOW:
            sendInFlight = false;
            if (hidNotifyEnabled && hidConHandle != HCI_CON_HANDLE_INVALID) {{
                BleGamepadReport toSend = activeReport;
                reportDirty = false;
                hids_device_send_input_report(
                    hidConHandle,
                    reinterpret_cast<const uint8_t*>(&toSend),
                    sizeof(toSend)
                );
            }}
            break;

        default:
            break;
    }}
}}
#endif

}} // namespace

Pico2WBleStatus pico2w_ble_get_status() {{
    return static_cast<Pico2WBleStatus>(oledBleStatus.load(std::memory_order_relaxed));
}}

uint8_t pico2w_ble_get_reset_progress() {{
    return oledResetProgress.load(std::memory_order_relaxed);
}}

bool Pico2WBleWifiAddon::available() {{
#if defined(PICO_CYW43_SUPPORTED) && defined(CYW43_ENABLE_BLUETOOTH) && (CYW43_ENABLE_BLUETOOTH == 1)
    return true;
#else
    return false;
#endif
}}

void Pico2WBleWifiAddon::setup() {{
#if defined(PICO_CYW43_SUPPORTED) && defined(CYW43_ENABLE_BLUETOOTH) && (CYW43_ENABLE_BLUETOOTH == 1)
    if (cyw43Ready) {{
        return;
    }}

    if (cyw43_arch_init() != 0) {{
        return;
    }}
    cyw43Ready = true;

#ifdef CYW43_WL_GPIO_LED_PIN
    cyw43_arch_gpio_put(CYW43_WL_GPIO_LED_PIN, 0);
    ledInitialized = true;
    lastLedState = false;
#endif

    setupBluetooth();
#endif
}}

void Pico2WBleWifiAddon::process() {{
#if defined(PICO_CYW43_SUPPORTED) && defined(CYW43_ENABLE_BLUETOOTH) && (CYW43_ENABLE_BLUETOOTH == 1) && defined(ENABLE_BLE)
    if (!cyw43Ready) {{
        oledBleStatus.store(static_cast<uint8_t>(Pico2WBleStatus::OFF), std::memory_order_relaxed);
        oledResetProgress.store(0u, std::memory_order_relaxed);
        return;
    }}

    const uint32_t nowMs = to_ms_since_boot(get_absolute_time());

    // 1. Pairing-Reset-Tastenkombination auf dem rohen Eingangs-State pruefen (kein Makro-Trigger)
    bool holdingResetVisual = false;
    uint8_t resetPct = 0u;
    Gamepad* rawGamepad = Storage::getInstance().GetGamepad();
    if (rawGamepad != nullptr) {{
        const bool comboHeld =
            (rawGamepad->state.buttons & BLE_RESET_COMBO_MASK) == BLE_RESET_COMBO_MASK;
        if (comboHeld) {{
            if (resetHoldStartMs == 0) {{
                resetHoldStartMs = nowMs;
            }}
            const uint32_t heldMs = nowMs - resetHoldStartMs;
            if (!resetTriggeredDuringHold && heldMs >= BLE_RESET_VISUAL_DELAY_MS) {{
                holdingResetVisual = true;
                const uint32_t pct = (heldMs * 100u) / BLE_RESET_HOLD_MS;
                resetPct = static_cast<uint8_t>(std::min<uint32_t>(pct, 100u));
            }}
            if (!resetTriggeredDuringHold && heldMs >= BLE_RESET_HOLD_MS) {{
                async_context_t* ctx = cyw43_arch_async_context();
                if (ctx != nullptr) {{
                    async_context_acquire_lock_blocking(ctx);
                    clearAllBlePairingsLocked();
                    async_context_release_lock(ctx);
                }}
                resetTriggeredDuringHold = true;
                resetConfirmUntilMs = nowMs + BLE_RESET_CONFIRM_MS;
                holdingResetVisual = false;
                resetPct = 100u;
            }}
        }} else {{
            resetHoldStartMs = 0;
            resetTriggeredDuringHold = false;
        }}
    }}

    // 2. Verarbeiteten Gamepad-State (inkl. SOCD, Makros, Side-Swap) per BLE-HID senden
    Gamepad* processedGamepad = Storage::getInstance().GetProcessedGamepad();
    if (processedGamepad != nullptr) {{
        const BleGamepadReport nextReport = buildReportFromGamepad(processedGamepad->state);
        const bool changed = (std::memcmp(&nextReport, &lastCoreReport, sizeof(BleGamepadReport)) != 0);

        if (changed || reportDirty) {{
            async_context_t* ctx = cyw43_arch_async_context();
            if (ctx != nullptr) {{
                async_context_acquire_lock_blocking(ctx);
                if (changed) {{
                    lastCoreReport = nextReport;
                    activeReport = nextReport;
                    reportDirty = true;
                }}
                if (hidNotifyEnabled && hidConHandle != HCI_CON_HANDLE_INVALID && reportDirty && !sendInFlight) {{
                    sendInFlight = true;
                    hids_device_request_can_send_now_event(hidConHandle);
                }}
                async_context_release_lock(ctx);
            }}
        }}
    }}

    // 3. Gemeinsamen Status fuer OLED-Overlay publizieren
    Pico2WBleStatus nextStatus = Pico2WBleStatus::OFF;
    if (!bleStackReady) {{
        nextStatus = Pico2WBleStatus::OFF;
    }} else if (static_cast<int32_t>(resetConfirmUntilMs - nowMs) > 0) {{
        nextStatus = Pico2WBleStatus::RESET_DONE;
        resetPct = 100u;
    }} else if (holdingResetVisual) {{
        nextStatus = Pico2WBleStatus::RESET_HOLD;
    }} else if (hidNotifyEnabled) {{
        nextStatus = Pico2WBleStatus::CONNECTED;
    }} else if (bleConnected) {{
        nextStatus = Pico2WBleStatus::CONNECTING;
    }} else {{
        nextStatus = Pico2WBleStatus::ADVERTISING;
    }}
    oledBleStatus.store(static_cast<uint8_t>(nextStatus), std::memory_order_relaxed);
    oledResetProgress.store(resetPct, std::memory_order_relaxed);

    // 4. Onboard-LED-Status ausserhalb des manuellen Locks aktualisieren
    updateStatusLed(nowMs, holdingResetVisual);
#endif
}}

void Pico2WBleWifiAddon::updateStatusLed(uint32_t nowMs, bool holdingReset) {{
#if defined(PICO_CYW43_SUPPORTED) && defined(CYW43_ENABLE_BLUETOOTH) && (CYW43_ENABLE_BLUETOOTH == 1) && defined(ENABLE_BLE) && defined(CYW43_WL_GPIO_LED_PIN)
    bool desiredLed = false;

    if (!bleStackReady) {{
        desiredLed = false;
    }} else if (static_cast<int32_t>(resetConfirmUntilMs - nowMs) > 0) {{
        // Schnelles Bestaetigungs-Blinken nach geloeschten Pairings (80 ms Takt)
        desiredLed = ((nowMs / 80u) % 2u) == 0u;
    }} else if (holdingReset) {{
        // Reset-Kombo erkannt, Countdown laeuft (180 ms Takt)
        desiredLed = ((nowMs / 180u) % 2u) == 0u;
    }} else if (hidNotifyEnabled) {{
        // Verbunden & spielbereit: Dauerlicht
        desiredLed = true;
    }} else if (bleConnected) {{
        // Verbunden, Pairing/HID-Aktivierung laeuft (250 ms Takt)
        desiredLed = ((nowMs / 250u) % 2u) == 0u;
    }} else {{
        // Advertising / bereit fuer Verbindung (500 ms Takt)
        desiredLed = ((nowMs / 500u) % 2u) == 0u;
    }}

    if (!ledInitialized || desiredLed != lastLedState) {{
        cyw43_arch_gpio_put(CYW43_WL_GPIO_LED_PIN, desiredLed ? 1 : 0);
        ledInitialized = true;
        lastLedState = desiredLed;
    }}
#else
    (void)nowMs;
    (void)holdingReset;
#endif
}}

void Pico2WBleWifiAddon::setupBluetooth() {{
#if defined(PICO_CYW43_SUPPORTED) && defined(CYW43_ENABLE_BLUETOOTH) && (CYW43_ENABLE_BLUETOOTH == 1)
    l2cap_init();
#if defined(ENABLE_BLE)
    sm_init();
    sm_set_io_capabilities(IO_CAPABILITY_NO_INPUT_NO_OUTPUT);
    sm_set_authentication_requirements(SM_AUTHREQ_BONDING);

#if defined(PICO2W_HAVE_GATT_DB)
    att_server_init(profile_data, nullptr, nullptr);
#endif

    // HOGP-Standard-Services initialisieren
    battery_service_server_init(100);
    device_information_service_server_init();
    device_information_service_server_set_manufacturer_name("GP2040-CE");
    device_information_service_server_set_model_number("Pico2W");
    device_information_service_server_set_pnp_id(0x02, 0x2E8A, 0x102A, 0x0100);

    hids_device_init(0, HID_GAMEPAD_REPORT_DESC, sizeof(HID_GAMEPAD_REPORT_DESC));
    hids_device_register_packet_handler(&hidsPacketHandler);

    buildBleAdvData();

    hciCallbackReg.callback = &hciPacketHandler;
    hci_add_event_handler(&hciCallbackReg);

    smCallbackReg.callback = &smPacketHandler;
    sm_add_event_handler(&smCallbackReg);
#endif
    hci_power_control(HCI_POWER_ON);
#endif
}}
"""


def build_oled_inc_block() -> str:
    return f"""{OLED_INC_START}
#if defined(PICO_CYW43_SUPPORTED) && defined(CYW43_ENABLE_BLUETOOTH) && (CYW43_ENABLE_BLUETOOTH == 1)
#if defined(__has_include)
#if __has_include("addons/pico2w_ble_wifi.h")
#include <string>
#include "addons/pico2w_ble_wifi.h"
#include "pico/time.h"
#define PICO2W_BLE_OLED_ENABLED 1
#endif
#endif
#endif
{OLED_INC_END}"""


def build_oled_draw_block(icon_x: int, icon_y: int) -> str:
    return f"""    {OLED_DRAW_START}
#if defined(PICO2W_BLE_OLED_ENABLED)
    {{
        const Pico2WBleStatus btStatus = pico2w_ble_get_status();
        auto* btRenderer = getRenderer();
        if (btStatus != Pico2WBleStatus::OFF && btRenderer != nullptr) {{
            static constexpr uint8_t BT_ICON_X = {icon_x}u;
            static constexpr uint8_t BT_ICON_Y = {icon_y}u;
            // 8x8-Pixel-Bluetooth-Rune (MSB links)
            static constexpr uint8_t BT_ICON_8X8[8] = {{
                0x10, // ...#....
                0x18, // ...##...
                0x54, // .#.#.#..
                0x38, // ..###...
                0x38, // ..###...
                0x54, // .#.#.#..
                0x18, // ...##...
                0x10  // ...#....
            }};

            auto drawBtIcon8x8 = [&](uint8_t baseX, uint8_t baseY, bool visible, bool invert) {{
                for (uint8_t row = 0; row < 8u; ++row) {{
                    const uint8_t bits = BT_ICON_8X8[row];
                    for (uint8_t col = 0; col < 8u; ++col) {{
                        uint32_t color = 0u;
                        if (visible) {{
                            const bool isRune = ((bits >> (7u - col)) & 0x01u) != 0u;
                            if (invert) {{
                                const bool isCorner =
                                    (row == 0u || row == 7u) && (col == 0u || col == 7u);
                                color = (isCorner || isRune) ? 0u : 1u;
                            }} else {{
                                color = isRune ? 1u : 0u;
                            }}
                        }}
                        btRenderer->drawPixel(
                            static_cast<uint8_t>(baseX + col),
                            static_cast<uint8_t>(baseY + row),
                            color
                        );
                    }}
                }}
            }};

            const uint32_t btNowMs = to_ms_since_boot(get_absolute_time());

            // 1. 8x8-Bluetooth-Icon oben rechts
            switch (btStatus) {{
                case Pico2WBleStatus::CONNECTED:
                    drawBtIcon8x8(BT_ICON_X, BT_ICON_Y, true, true);
                    break;
                case Pico2WBleStatus::CONNECTING:
                    drawBtIcon8x8(BT_ICON_X, BT_ICON_Y, ((btNowMs / 250u) % 2u) == 0u, false);
                    break;
                case Pico2WBleStatus::ADVERTISING:
                    drawBtIcon8x8(BT_ICON_X, BT_ICON_Y, ((btNowMs / 500u) % 2u) == 0u, false);
                    break;
                case Pico2WBleStatus::RESET_HOLD:
                    drawBtIcon8x8(BT_ICON_X, BT_ICON_Y, true, ((btNowMs / 180u) % 2u) == 0u);
                    break;
                case Pico2WBleStatus::RESET_DONE:
                    drawBtIcon8x8(BT_ICON_X, BT_ICON_Y, true, ((btNowMs / 80u) % 2u) == 0u);
                    break;
                default:
                    break;
            }}

            // 2. Zentriertes Popup-Banner beim Pairing-Reset (Zeile 3..4)
            if (btStatus == Pico2WBleStatus::RESET_HOLD) {{
                const uint8_t pct = pico2w_ble_get_reset_progress();
                const size_t filled = (static_cast<size_t>(pct) * 11u) / 100u;
                std::string bar = "  [";
                for (size_t i = 0; i < 11u; ++i) {{
                    bar.push_back((i < filled) ? '#' : '.');
                }}
                bar += "]  ";
                btRenderer->drawText(2, 3, "  BT RESET HOLD  ", true);
                btRenderer->drawText(2, 4, bar, true);
            }} else if (btStatus == Pico2WBleStatus::RESET_DONE) {{
                btRenderer->drawText(2, 3, "   BT PAIRINGS   ", true);
                btRenderer->drawText(2, 4, "   GELOESCHT!    ", true);
            }}
        }}
    }}
#endif
    {OLED_DRAW_END}"""


def cmake_uses_plain_link_signature(cmake_text: str) -> bool:
    """Prueft, ob CMakeLists.txt target_link_libraries ohne PRIVATE/PUBLIC/INTERFACE nutzt."""
    outside = cmake_text
    if CMAKE_MARKER_START in cmake_text and CMAKE_MARKER_END in cmake_text:
        before = cmake_text.split(CMAKE_MARKER_START, 1)[0]
        after = cmake_text.split(CMAKE_MARKER_END, 1)[1]
        outside = before + "\n" + after

    pattern = re.compile(
        r"target_link_libraries\s*\(\s*(?:\$\{PROJECT_NAME\}|GP2040-CE)\s+([^\s\)]+)",
        flags=re.IGNORECASE,
    )
    for match in pattern.finditer(outside):
        first_arg = match.group(1).upper()
        if first_arg not in ("PRIVATE", "PUBLIC", "INTERFACE"):
            return True
    return False


def build_cmake_block(
    board_dir_rel: str,
    flash_offset: str,
    flash_size: int,
    add_addon_source: bool,
    plain_link_sig: bool,
) -> str:
    addon_source_block = ""
    if add_addon_source:
        addon_source_block = """  if(EXISTS "${CMAKE_CURRENT_LIST_DIR}/src/addons/pico2w_ble_wifi.cpp")
    target_sources(${PROJECT_NAME} PRIVATE
      ${CMAKE_CURRENT_LIST_DIR}/src/addons/pico2w_ble_wifi.cpp
    )
  endif()

"""

    link_kw = "" if plain_link_sig else " PRIVATE"

    return f"""{CMAKE_MARKER_START}
option(ENABLE_BLUETOOTH "Bluetooth (CYW43439 / BTstack) aktivieren" OFF)
set(BT_MODE "ble" CACHE STRING "Bluetooth-Modus: ble, classic oder both")
set(BT_FLASH_BANK_OFFSET "{flash_offset}" CACHE STRING "Flash-Offset fuer BTstack Pairing-Bank (4 MB Pico 2 W)")
set(BT_FLASH_BANK_SIZE "{flash_size}" CACHE STRING "Groesse der BTstack Pairing-Bank in Bytes (2 x 4 KB Sektoren)")

if(PICO_BOARD STREQUAL "pico2_w")
{addon_source_block}  # Reiner CYW43-Treiber ohne lwIP/WLAN-Stack (setzt CYW43_LWIP=0, inkl. async_context fuer BTstack)
  target_link_libraries(${{PROJECT_NAME}}{link_kw}
    pico_cyw43_arch_none
  )

  if(ENABLE_BLUETOOTH)
    if(NOT PICO_BTSTACK_PATH AND NOT TARGET pico_btstack_cyw43)
      message(FATAL_ERROR "BTstack-Submodul fehlt. Fuehre 'git -C $PICO_SDK_PATH submodule update --init lib/btstack lib/cyw43-driver' aus.")
    endif()

    target_include_directories(${{PROJECT_NAME}} PRIVATE
      ${{CMAKE_CURRENT_LIST_DIR}}/{board_dir_rel}
      ${{CMAKE_CURRENT_BINARY_DIR}}
    )

    target_compile_definitions(${{PROJECT_NAME}} PRIVATE
      CYW43_ENABLE_BLUETOOTH=1
      PICO_FLASH_BANK_STORAGE_OFFSET=${{BT_FLASH_BANK_OFFSET}}
      PICO_FLASH_BANK_TOTAL_SIZE=${{BT_FLASH_BANK_SIZE}}
    )

    target_link_libraries(${{PROJECT_NAME}}{link_kw}
      pico_btstack_cyw43
    )

    if(BT_MODE STREQUAL "ble" OR BT_MODE STREQUAL "both")
      target_link_libraries(${{PROJECT_NAME}}{link_kw} pico_btstack_ble)
    elseif(NOT BT_MODE STREQUAL "classic")
      message(FATAL_ERROR "Ungueltiger BT_MODE='${{BT_MODE}}'. Erlaubt: ble, classic, both.")
    endif()

    if(BT_MODE STREQUAL "classic" OR BT_MODE STREQUAL "both")
      target_link_libraries(${{PROJECT_NAME}}{link_kw} pico_btstack_classic)
    endif()

    set(PICO2W_GATT_FILE "${{CMAKE_CURRENT_LIST_DIR}}/{board_dir_rel}/controller.gatt")
    if(EXISTS "${{PICO2W_GATT_FILE}}")
      pico_btstack_make_gatt_header(${{PROJECT_NAME}} PRIVATE "${{PICO2W_GATT_FILE}}")
    endif()
  endif()
endif()
{CMAKE_MARKER_END}
"""


def detect_repo_root(explicit_root: str | None) -> Path:
    if explicit_root:
        return Path(explicit_root).resolve()
    script_parent = Path(__file__).resolve().parent.parent
    if (script_parent / "CMakeLists.txt").exists():
        return script_parent
    cwd = Path.cwd().resolve()
    if (cwd / "CMakeLists.txt").exists():
        return cwd
    return script_parent


def write_file_report(path: Path, content: str, root: Path, dry_run: bool) -> None:
    existed = path.exists()
    if existed and path.read_text(encoding="utf-8") == content:
        print(f"[SKIP] Unveraendert: {path.relative_to(root)}")
        return
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    action = "DRY-RUN" if dry_run else ("Aktualisiert" if existed else "Erstellt")
    print(f"[OK]   {action}: {path.relative_to(root)}")


def replace_or_insert_block(
    text: str, marker_start: str, marker_end: str, block: str, anchor: str | None = None
) -> tuple[str, str]:
    if marker_start in text and marker_end in text:
        before = text.split(marker_start, 1)[0]
        after = text.split(marker_end, 1)[1].lstrip("\r\n")
        updated = f"{before}{block}\n{after}" if after else f"{before}{block}"
        return updated, "Aktualisiert"
    if anchor and anchor in text:
        updated = text.replace(anchor, f"{block}\n{anchor}", 1)
        return updated, "Eingefuegt"
    return f"{text.rstrip()}\n\n{block}", "Angehaengt"


def find_matching_brace(text: str, open_brace_idx: int) -> int:
    """Findet die passende schliessende '}' unter Ignorieren von Strings und Kommentaren."""
    depth = 0
    i = open_brace_idx
    n = len(text)
    in_line_comment = False
    in_block_comment = False
    in_string = False
    in_char = False

    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
        elif in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 1
        elif in_string:
            if ch == "\\":
                i += 1
            elif ch == '"':
                in_string = False
        elif in_char:
            if ch == "\\":
                i += 1
            elif ch == "'":
                in_char = False
        else:
            if ch == "/" and nxt == "/":
                in_line_comment = True
                i += 1
            elif ch == "/" and nxt == "*":
                in_block_comment = True
                i += 1
            elif ch == '"':
                in_string = True
            elif ch == "'":
                in_char = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return i
        i += 1

    return -1


def inspect_gpaddon_interface(root: Path) -> tuple[bool, bool, bool]:
    gpaddon = root / "headers" / "gpaddon.h"
    if not gpaddon.exists():
        return (True, True, True)
    content = gpaddon.read_text(encoding="utf-8", errors="ignore")
    has_preprocess = bool(re.search(r"\bvoid\s+preprocess\s*\(", content))
    has_postprocess = bool(re.search(r"\bvoid\s+postprocess\s*\(\s*bool", content))
    has_reinit = bool(re.search(r"\bvoid\s+reinit\s*\(", content))
    return (has_preprocess, has_postprocess, has_reinit)


def patch_gp2040aux(root: Path, dry_run: bool) -> None:
    aux_file = root / "src" / "gp2040aux.cpp"
    if not aux_file.exists():
        print("[WARN] src/gp2040aux.cpp nicht gefunden - Add-on-Registrierung uebersprungen.")
        return

    original = aux_file.read_text(encoding="utf-8")
    text = original

    inc_block = f'{CPP_INC_START}\n#include "addons/pico2w_ble_wifi.h"\n{CPP_INC_END}'
    if CPP_INC_START in text and CPP_INC_END in text:
        text, _ = replace_or_insert_block(text, CPP_INC_START, CPP_INC_END, inc_block)
    elif '#include "addons/pico2w_ble_wifi.h"' not in text:
        matches = list(re.finditer(r'^#include\s+"addons/[^"]+"\s*$', text, flags=re.MULTILINE))
        if not matches:
            matches = list(re.finditer(r'^#include\s+[<"][^>"]+[>"]\s*$', text, flags=re.MULTILINE))
        if matches:
            pos = matches[-1].end()
            text = f"{text[:pos]}\n{inc_block}{text[pos:]}"
        else:
            text = f"{inc_block}\n\n{text}"

    reg_block = f"    {CPP_REG_START}\n    addons.LoadAddon(new Pico2WBleWifiAddon());\n    {CPP_REG_END}"
    if CPP_REG_START in text and CPP_REG_END in text:
        before = text.split(CPP_REG_START, 1)[0].rstrip(" \t")
        after = text.split(CPP_REG_END, 1)[1].lstrip("\r\n")
        text = f"{before}{reg_block}\n{after}"
    elif "Pico2WBleWifiAddon" not in text:
        load_matches = list(re.finditer(r"^[ \t]*addons\.LoadAddon\([^;]+;\s*$", text, flags=re.MULTILINE))
        if load_matches:
            pos = load_matches[-1].end()
            text = f"{text[:pos]}\n{reg_block}{text[pos:]}"
        else:
            print("[WARN] Kein addons.LoadAddon(...) in src/gp2040aux.cpp gefunden - bitte manuell registrieren.")

    if text == original:
        print("[SKIP] Unveraendert: src/gp2040aux.cpp")
        return

    if not dry_run:
        aux_file.write_text(text, encoding="utf-8")
    tag = "DRY-RUN" if dry_run else "Gepatcht"
    print(f"[OK]   {tag}: src/gp2040aux.cpp (Pico2WBleWifiAddon auf Core 1)")


def patch_button_layout_screen(
    root: Path, icon_x: int, icon_y: int, dry_run: bool
) -> None:
    screen_file = root / "src" / "display" / "ui" / "screens" / "ButtonLayoutScreen.cpp"
    if not screen_file.exists():
        print("[WARN] src/display/ui/screens/ButtonLayoutScreen.cpp nicht gefunden - OLED-Patch uebersprungen.")
        return

    original = screen_file.read_text(encoding="utf-8")
    text = original

    inc_block = build_oled_inc_block()
    if OLED_INC_START in text and OLED_INC_END in text:
        text, _ = replace_or_insert_block(text, OLED_INC_START, OLED_INC_END, inc_block)
    else:
        inc_matches = list(re.finditer(r'^#include\s+[<"][^>"]+[>"]\s*$', text, flags=re.MULTILINE))
        if inc_matches:
            pos = inc_matches[-1].end()
            text = f"{text[:pos]}\n\n{inc_block}{text[pos:]}"
        else:
            text = f"{inc_block}\n\n{text}"

    draw_block = build_oled_draw_block(icon_x, icon_y)
    if OLED_DRAW_START in text and OLED_DRAW_END in text:
        before = text.split(OLED_DRAW_START, 1)[0].rstrip(" \t")
        after = text.split(OLED_DRAW_END, 1)[1].lstrip("\r\n")
        text = f"{before}{draw_block}\n{after}"
    else:
        fn_match = re.search(
            r"void\s+ButtonLayoutScreen::drawScreen\s*\(\s*\)\s*\{", text
        )
        if not fn_match:
            print("[WARN] ButtonLayoutScreen::drawScreen() nicht gefunden - OLED-Draw-Hook uebersprungen.")
            return
        open_brace = fn_match.end() - 1
        close_brace = find_matching_brace(text, open_brace)
        if close_brace == -1:
            print("[WARN] Ende von ButtonLayoutScreen::drawScreen() nicht erkannt - OLED-Draw-Hook uebersprungen.")
            return
        text = f"{text[:close_brace].rstrip()}\n\n{draw_block}\n{text[close_brace:]}"

    if text == original:
        print("[SKIP] Unveraendert: src/display/ui/screens/ButtonLayoutScreen.cpp")
        return

    if not dry_run:
        screen_file.write_text(text, encoding="utf-8")
    tag = "DRY-RUN" if dry_run else "Gepatcht"
    print(f"[OK]   {tag}: src/display/ui/screens/ButtonLayoutScreen.cpp (8x8 BLE-Icon @ {icon_x},{icon_y} & Reset-Popup)")


def cmake_already_globs_addons(cmake_text: str) -> bool:
    if "src/addons/pico2w_ble_wifi.cpp" in cmake_text:
        before_block = cmake_text.split(CMAKE_MARKER_START, 1)[0]
        after_block = cmake_text.split(CMAKE_MARKER_END, 1)[1] if CMAKE_MARKER_END in cmake_text else ""
        if "src/addons/pico2w_ble_wifi.cpp" in before_block + after_block:
            return True
    return bool(re.search(r"file\s*\(\s*GLOB(?:_RECURSE)?[^)]*src/addons", cmake_text, flags=re.IGNORECASE))


def patch_cmakelists(
    root: Path,
    board_dir_rel: str,
    flash_offset: str,
    flash_size: int,
    include_addon: bool,
    dry_run: bool,
) -> bool:
    cmake_path = root / "CMakeLists.txt"
    if not cmake_path.exists():
        print(f"[FEHLER] Nicht gefunden: {cmake_path}", file=sys.stderr)
        return False

    original = cmake_path.read_text(encoding="utf-8")
    add_addon_source = include_addon and not cmake_already_globs_addons(original)
    plain_link_sig = cmake_uses_plain_link_signature(original)
    block = build_cmake_block(
        board_dir_rel=board_dir_rel.replace("\\", "/"),
        flash_offset=flash_offset,
        flash_size=flash_size,
        add_addon_source=add_addon_source,
        plain_link_sig=plain_link_sig,
    )
    updated, action = replace_or_insert_block(
        text=original,
        marker_start=CMAKE_MARKER_START,
        marker_end=CMAKE_MARKER_END,
        block=block,
        anchor="pico_add_extra_outputs(${PROJECT_NAME})",
    )

    if updated == original:
        print("[SKIP] Unveraendert: CMakeLists.txt")
        return True

    if not dry_run:
        cmake_path.write_text(updated, encoding="utf-8")
    tag = "DRY-RUN" if dry_run else action
    sig_label = "plain" if plain_link_sig else "keyword"
    print(f"[OK]   {tag}: CMakeLists.txt (BLE-HID, {sig_label}-link, pico_cyw43_arch_none, BT Flash-Offset={flash_offset}, Groesse={flash_size} B)")
    return True


def validate_hex_offset(value: str) -> str:
    try:
        parsed = int(value, 16)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Ungueltiger Offset: {value}") from exc
    if parsed % 0x1000 != 0:
        raise argparse.ArgumentTypeError(
            f"Offset muss auf 4-KB-Sektorgrenze (0x1000) liegen: {value}"
        )
    return f"0x{parsed:06X}"


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Patcht GP2040-CE fuer BLE HID-over-GATT Gamepad (BTstack, ohne WLAN) inkl. 8x8 OLED-Icon auf dem Pico 2 W."
    )
    parser.add_argument("--root", default=None, help="Pfad zum Repository-Root (Standard: automatisch erkannt).")
    parser.add_argument("--board-dir", default="configs/Pico2W", help="Relativer Board-Konfigurationsordner.")
    parser.add_argument("--flash-offset", type=validate_hex_offset, default="0x3EE000", help="Flash-Offset der BTstack-Pairing-Bank.")
    parser.add_argument("--flash-size", type=int, default=8192, help="Groesse der BTstack-Pairing-Bank in Bytes.")
    parser.add_argument("--device-name", default="GP2040-Pico2W", help="BLE-Advertising- und GAP-Geraetename.")
    parser.add_argument("--reset-hold-ms", type=int, default=3000, help="Haltezeit in ms fuer den BLE-Pairing-Reset (Standard: 3000).")
    parser.add_argument("--oled-icon-x", type=int, default=120, help="X-Position (0..120) fuer das 8x8-OLED-Icon (Standard: 120).")
    parser.add_argument("--oled-icon-y", type=int, default=0, help="Y-Position (0..56) fuer das 8x8-OLED-Icon (Standard: 0).")
    parser.add_argument("--skip-addon", action="store_true", help="Kein Add-on erzeugen/registrieren.")
    parser.add_argument("--skip-oled", action="store_true", help="Keinen OLED-Status-Patch in ButtonLayoutScreen.cpp anwenden.")
    parser.add_argument("--skip-lwip-weak", action="store_true", help="Kompatibilitaets-Flag (nicht mehr noetig ohne lwIP).")
    parser.add_argument("--dry-run", action="store_true", help="Zeigt geplante Aenderungen an, ohne Dateien zu schreiben.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    if args.flash_size < 8192 or args.flash_size % 4096 != 0:
        print("[FEHLER] --flash-size muss mindestens 8192 und ein Vielfaches von 4096 sein.", file=sys.stderr)
        return 1
    if args.reset_hold_ms < 500:
        print("[FEHLER] --reset-hold-ms muss mindestens 500 ms betragen.", file=sys.stderr)
        return 1
    if not (0 <= args.oled_icon_x <= 120) or not (0 <= args.oled_icon_y <= 56):
        print("[FEHLER] --oled-icon-x muss 0..120 und --oled-icon-y muss 0..56 sein.", file=sys.stderr)
        return 1

    root = detect_repo_root(args.root)
    board_dir = root / args.board_dir

    print(f"=== Pico 2 W BLE-HID Gamepad + 8x8 OLED-Icon Patch ({'DRY-RUN' if args.dry_run else 'LIVE'}) ===")
    print(f"Repo-Root : {root}")
    print(f"Board-Dir : {args.board_dir}")
    print(f"BT-Flash  : {args.flash_offset} ({args.flash_size} Bytes)")
    print(f"Reset-Hold: {args.reset_hold_ms} ms (S1+S2+L1+R1)")
    if not args.skip_oled:
        print(f"OLED-Icon : x={args.oled_icon_x}, y={args.oled_icon_y} (8x8 px)")

    write_file_report(board_dir / "btstack_config.h", BTSTACK_CONFIG_TEMPLATE, root, args.dry_run)
    write_file_report(board_dir / "controller.gatt", build_gatt_content(args.device_name), root, args.dry_run)

    if not args.skip_addon:
        has_pre, has_post, has_reinit = inspect_gpaddon_interface(root)
        write_file_report(
            root / "headers" / "addons" / "pico2w_ble_wifi.h",
            build_addon_header(has_pre, has_post, has_reinit),
            root,
            args.dry_run,
        )
        write_file_report(
            root / "src" / "addons" / "pico2w_ble_wifi.cpp",
            build_addon_cpp(args.device_name, args.reset_hold_ms),
            root,
            args.dry_run,
        )
        patch_gp2040aux(root, args.dry_run)

        if not args.skip_oled:
            patch_button_layout_screen(root, args.oled_icon_x, args.oled_icon_y, args.dry_run)

    if not patch_cmakelists(
        root=root,
        board_dir_rel=args.board_dir,
        flash_offset=args.flash_offset,
        flash_size=args.flash_size,
        include_addon=not args.skip_addon,
        dry_run=args.dry_run,
    ):
        return 1

    print("=== Fertig ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
