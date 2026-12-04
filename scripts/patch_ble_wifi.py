#!/usr/bin/env python3
"""
Patch: WLAN (CYW43 + lwIP) & Bluetooth Low Energy (BTstack BLE) fuer Pico 2 W (RP2350) in GP2040-CE.

Was dieser Patch erledigt:
  1. Erstellt headers/btstack_config.h (Pico SDK 2.x BTstack BLE Konfiguration).
  2. Erstellt headers/addons/pico2w_wifi_secrets.h sicher aus den Umgebungsvariablen
     WIFI_SSID / WIFI_PASSWORD (GitHub Secrets, Sonderzeichen-sicher als C-String escaped).
  3. Passt lib/lwip-port/lwipopts.h fuer CYW43 STA/DHCP/DNS/Hostname an und markiert
     doppelte lwIP-Systemfunktionen (sys_now, sys_arch_protect, sys_arch_unprotect, sys_jiffies)
     in lib/ (rndis, lwip-port, httpd) sowie src/ als weak, damit pico_lwip_nosys
     (pico_cyw43_arch_lwip_poll) kollisionsfrei linkt.
  4. Erstellt das Core-1-Addon Pico2WBleWifiAddon (headers/ & src/addons/pico2w_ble_wifi.*)
     inkl. aller Pflicht-Overrides von GPAddon.
  5. Registriert das Add-on in src/gp2040aux.cpp (Core 1) und konfiguriert CMakeLists.txt
     inkl. kollisionsfreiem BTstack-Flash-Offset unterhalb von FlashPROM (32 KB oder 64 KB).
"""

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(".")
CMAKE_FILE = ROOT / "CMakeLists.txt"
FLASHPROM_H = ROOT / "lib" / "FlashPROM" / "src" / "FlashPROM.h"
LWIPOPTS_H = ROOT / "lib" / "lwip-port" / "lwipopts.h"
GP2040AUX_CPP = ROOT / "src" / "gp2040aux.cpp"
BTSTACK_CONFIG_H = ROOT / "headers" / "btstack_config.h"
WIFI_SECRETS_H = ROOT / "headers" / "addons" / "pico2w_wifi_secrets.h"
ADDON_H = ROOT / "headers" / "addons" / "pico2w_ble_wifi.h"
ADDON_CPP = ROOT / "src" / "addons" / "pico2w_ble_wifi.cpp"

BTSTACK_CONFIG_CONTENT = """#ifndef _PICO_BTSTACK_BTSTACK_CONFIG_H
#define _PICO_BTSTACK_BTSTACK_CONFIG_H

// BTstack Konfiguration fuer GP2040-CE auf Raspberry Pi Pico W / Pico 2 W (BLE)
#ifndef ENABLE_BLE
#define ENABLE_BLE
#endif

#define ENABLE_LE_PERIPHERAL
#define ENABLE_LE_CENTRAL
#define ENABLE_L2CAP_LE_CREDIT_BASED_FLOW_CONTROL_MODE
#define ENABLE_LE_DATA_LENGTH_EXTENSION
#define ENABLE_LE_SECURE_CONNECTIONS
#define ENABLE_SOFTWARE_AES128
#define ENABLE_MICRO_ECC_FOR_LE_SECURE_CONNECTIONS

#define ENABLE_LOG_ERROR
#define ENABLE_PRINTF_HEXDUMP

// Puffer & Verbindungslimits (statische Allokation ohne HAVE_MALLOC)
#define HCI_OUTGOING_PRE_BUFFER_SIZE 4
#define HCI_ACL_PAYLOAD_SIZE (1691 + 4)
#define HCI_ACL_CHUNK_SIZE_ALIGNMENT 4
#define MAX_NR_HCI_CONNECTIONS 2
#define MAX_NR_L2CAP_SERVICES 4
#define MAX_NR_L2CAP_CHANNELS 4
#define MAX_NR_GATT_CLIENTS 1
#define MAX_NR_SM_LOOKUP_ENTRIES 3
#define MAX_NR_WHITELIST_ENTRIES 16
#define MAX_NR_LE_DEVICE_DB_ENTRIES 16

// Feste ATT-DB-Groesse
#define MAX_ATT_DB_SIZE 512

// BTstack HAL Konfiguration
#define HAVE_EMBEDDED_TIME_MS
#define HAVE_ASSERT
#define HCI_RESET_RESEND_TIMEOUT_MS 1000

// Persistenter Flash-Speicher fuer BLE-Bonding (Offset wird in CMakeLists.txt unterhalb von FlashPROM gelegt)
#define NVM_NUM_DEVICE_DB_ENTRIES 16
#define NVM_NUM_LINK_KEYS 16

#define MAX_NR_CONTROLLER_ACL_BUFFERS 3
#define MAX_NR_CONTROLLER_SCO_PACKETS 0

#endif // _PICO_BTSTACK_BTSTACK_CONFIG_H
"""

ADDON_H_CONTENT = """#ifndef _PICO2W_BLE_WIFI_H_
#define _PICO2W_BLE_WIFI_H_

#include "gpaddon.h"
#include <stdint.h>

#define Pico2WBleWifiName "Pico2WBleWifi"

class Pico2WBleWifiAddon : public GPAddon {
public:
    bool available() override;
    void setup() override;
    void preprocess() override {}
    void process() override;
    void postprocess(bool sent) override { (void)sent; }
    void reinit() override {}
    std::string name() override { return Pico2WBleWifiName; }

private:
    bool initialized = false;
    bool wifiConnecting = false;
    bool wifiConnected = false;
    bool bleStarted = false;
    uint32_t lastWifiAttemptMs = 0;
    uint32_t lastStatusCheckMs = 0;
};

#endif // _PICO2W_BLE_WIFI_H_
"""


def c_string_literal(value: str) -> str:
    """Escaped einen Python-String sicher als C/C++-String-Literal (inkl. Sonderzeichen)."""
    return json.dumps(value, ensure_ascii=True)


def write_wifi_secrets_header() -> None:
    ssid = os.environ.get("WIFI_SSID", "")
    password = os.environ.get("WIFI_PASSWORD", "")
    content = (
        "#ifndef _PICO2W_WIFI_SECRETS_H_\n"
        "#define _PICO2W_WIFI_SECRETS_H_\n\n"
        "// Automatisch beim Build aus GitHub Secrets erzeugt (nicht ins Repository committen)\n"
        f"#define GP2040_WIFI_SSID {c_string_literal(ssid)}\n"
        f"#define GP2040_WIFI_PASSWORD {c_string_literal(password)}\n\n"
        "#endif // _PICO2W_WIFI_SECRETS_H_\n"
    )
    WIFI_SECRETS_H.parent.mkdir(parents=True, exist_ok=True)
    WIFI_SECRETS_H.write_text(content, encoding="utf-8")
    status = "gesetzt" if ssid else "leer (nur BLE aktiv)"
    print(f"[OK] Geschrieben: {WIFI_SECRETS_H.as_posix()} (WIFI_SSID: {status})")


def detect_config_mode_guard() -> tuple[str, str]:
    """
    Prueft, welche Methode im Repository existiert, um den USB-WebConfig-Modus zu erkennen,
    damit CYW43 lwIP im WebConfig-Modus nicht mit USB-RNDIS (http://192.168.7.1) kollidiert.
    """
    dm_h = ROOT / "headers" / "drivermanager.h"
    if dm_h.exists():
        text = dm_h.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"\bbool\s+isConfigMode\s*\(", text):
            return '#include "drivermanager.h"', "if (DriverManager::getInstance().isConfigMode()) return false;"

    sm_h = ROOT / "headers" / "storagemanager.h"
    if sm_h.exists():
        text = sm_h.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"\bbool\s+GetConfigMode\s*\(", text):
            return '#include "storagemanager.h"', "if (Storage::getInstance().GetConfigMode()) return false;"
        if re.search(r"\bbool\s+getConfigMode\s*\(", text):
            return '#include "storagemanager.h"', "if (Storage::getInstance().getConfigMode()) return false;"

    return "", "// Kein separater ConfigMode-Guard gefunden - Add-on bleibt auf Core 1 aktiv."


def build_addon_cpp(guard_include: str, guard_stmt: str) -> str:
    return f"""#include "addons/pico2w_ble_wifi.h"

#if defined(PICO_CYW43_SUPPORTED) && PICO_CYW43_SUPPORTED && defined(GP2040_ENABLE_PICO2W_BLE_WIFI)

{guard_include}
#include "addons/pico2w_wifi_secrets.h"
#include "pico/stdlib.h"
#include "pico/cyw43_arch.h"
#include "btstack.h"
#include <string.h>

#ifndef GP2040_WIFI_SSID
#define GP2040_WIFI_SSID ""
#endif

#ifndef GP2040_WIFI_PASSWORD
#define GP2040_WIFI_PASSWORD ""
#endif

namespace {{

static btstack_packet_callback_registration_t hci_event_callback_registration;

// BLE Advertising-Paket ("GP2040-CE Pico2W")
static uint8_t ble_adv_data[] = {{
    // Flags: General Discoverable, BR/EDR not supported
    0x02, BLUETOOTH_DATA_TYPE_FLAGS, 0x06,
    // Complete Local Name: "GP2040-CE Pico2W" (16 Zeichen + 1 Byte Typ = 17 = 0x11)
    0x11, BLUETOOTH_DATA_TYPE_COMPLETE_LOCAL_NAME,
    'G', 'P', '2', '0', '4', '0', '-', 'C', 'E', ' ', 'P', 'i', 'c', 'o', '2', 'W'
}};

static void ble_packet_handler(uint8_t packet_type, uint16_t channel, uint8_t *packet, uint16_t size) {{
    (void)channel;
    (void)size;
    if (packet_type != HCI_EVENT_PACKET) {{
        return;
    }}
    if (hci_event_packet_get_type(packet) == BTSTACK_EVENT_STATE) {{
        if (btstack_event_state_get_state(packet) == HCI_STATE_WORKING) {{
            bd_addr_t null_addr = {{0}};
            gap_advertisements_set_params(0x0050, 0x00A0, 0, 0, null_addr, 0x07, 0x00);
            gap_advertisements_set_data(static_cast<uint8_t>(sizeof(ble_adv_data)), ble_adv_data);
            gap_advertisements_enable(1);
        }}
    }}
}}

static uint32_t current_ms() {{
    return to_ms_since_boot(get_absolute_time());
}}

static bool start_wifi_connect_async() {{
    const char *ssid = GP2040_WIFI_SSID;
    const char *pass = GP2040_WIFI_PASSWORD;
    if (ssid[0] == '\\0') {{
        return false;
    }}
    uint32_t auth = (pass[0] == '\\0') ? CYW43_AUTH_OPEN : CYW43_AUTH_WPA2_AES_PSK;
    return cyw43_arch_wifi_connect_async(ssid, pass, auth) == 0;
}}

}} // namespace

bool Pico2WBleWifiAddon::available() {{
    {guard_stmt}
    return true;
}}

void Pico2WBleWifiAddon::setup() {{
    if (initialized) {{
        return;
    }}

    if (cyw43_arch_init() != 0) {{
        return;
    }}
    initialized = true;

    // 1. WLAN STA-Modus non-blocking starten (falls WIFI_SSID gesetzt)
    cyw43_arch_enable_sta_mode();
    if (GP2040_WIFI_SSID[0] != '\\0') {{
        wifiConnecting = start_wifi_connect_async();
        lastWifiAttemptMs = current_ms();
    }}

    // 2. BTstack BLE initialisieren & starten
    l2cap_init();
    sm_init();
    hci_event_callback_registration.callback = &ble_packet_handler;
    hci_add_event_handler(&hci_event_callback_registration);
    hci_power_control(HCI_POWER_ON);
    bleStarted = true;

    lastStatusCheckMs = current_ms();
}}

void Pico2WBleWifiAddon::process() {{
    if (!initialized) {{
        return;
    }}

    // Bedient CYW43 WLAN/lwIP und BTstack BLE im Polling-Modus auf Core 1
    cyw43_arch_poll();

    const uint32_t now = current_ms();
    if ((now - lastStatusCheckMs) < 1000U) {{
        return;
    }}
    lastStatusCheckMs = now;

    if (GP2040_WIFI_SSID[0] == '\\0') {{
        return;
    }}

    int linkStatus = cyw43_tcpip_link_status(&cyw43_state, CYW43_ITF_STA);
    bool isUp = (linkStatus == CYW43_LINK_UP);
    if (isUp != wifiConnected) {{
        wifiConnected = isUp;
        cyw43_arch_gpio_put(CYW43_WL_GPIO_LED_PIN, wifiConnected ? 1 : 0);
    }}

    if (!wifiConnected && (now - lastWifiAttemptMs) >= 15000U) {{
        wifiConnecting = start_wifi_connect_async();
        lastWifiAttemptMs = now;
    }}
}}

#else

bool Pico2WBleWifiAddon::available() {{
    return false;
}}

void Pico2WBleWifiAddon::setup() {{}}

void Pico2WBleWifiAddon::process() {{}}

#endif
"""


def detect_eeprom_size_bytes() -> int:
    """Liest die aktuelle EEPROM_SIZE_BYTES-Groesse aus lib/FlashPROM/src/FlashPROM.h."""
    if not FLASHPROM_H.exists():
        return 0x8000
    text = FLASHPROM_H.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"#define\s+EEPROM_SIZE_BYTES\s+(0x[0-9a-fA-F]+|\d+)", text)
    if not m:
        return 0x8000
    val = int(m.group(1), 0)
    return val if val >= 0x1000 else 0x8000


def patch_lwip_port() -> None:
    """Aktiviert die fuer CYW43 noetigen lwIP-Optionen und macht lwIP-Sys-Hooks link-sicher."""
    if LWIPOPTS_H.exists():
        original = LWIPOPTS_H.read_text(encoding="utf-8")
        marker = "// [patch_ble_wifi] CYW43 lwIP Optionen"
        if marker not in original:
            addition = (
                f"\n{marker}\n"
                "#undef LWIP_DHCP\n"
                "#define LWIP_DHCP 1\n"
                "#undef LWIP_DNS\n"
                "#define LWIP_DNS 1\n"
                "#undef LWIP_NETIF_HOSTNAME\n"
                "#define LWIP_NETIF_HOSTNAME 1\n"
                "#undef LWIP_NETIF_STATUS_CALLBACK\n"
                "#define LWIP_NETIF_STATUS_CALLBACK 1\n"
                "#undef LWIP_NETIF_LINK_CALLBACK\n"
                "#define LWIP_NETIF_LINK_CALLBACK 1\n"
                "#undef LWIP_IGMP\n"
                "#define LWIP_IGMP 1\n"
                "#undef MEMP_NUM_SYS_TIMEOUT\n"
                "#define MEMP_NUM_SYS_TIMEOUT 16\n"
            )
            endif_matches = list(re.finditer(r"^\s*#endif\b.*$", original, flags=re.MULTILINE))
            if endif_matches:
                pos = endif_matches[-1].start()
                updated = original[:pos] + addition + "\n" + original[pos:]
            else:
                updated = original.rstrip() + "\n" + addition
            LWIPOPTS_H.write_text(updated, encoding="utf-8")
            print(f"[OK] Gepatcht: {LWIPOPTS_H.as_posix()}")
        else:
            print(f"[INFO] Bereits im Zielzustand: {LWIPOPTS_H.as_posix()}")
    else:
        print(f"[WARN] Nicht gefunden: {LWIPOPTS_H.as_posix()}")

    # Doppelte lwIP-Systemfunktionen (sys_now, sys_arch_protect, sys_arch_unprotect, sys_jiffies)
    # in GP2040-CE (z. B. lib/rndis/rndis.c) als weak markieren, damit pico_lwip_nosys ohne
    # multiple-definition-Konflikt linkt.
    lwip_sys_re = re.compile(
        r"^([ \t]*(?:extern\s+\"C\"\s+)?)"
        r"(?!.*__attribute__\s*\(\s*\(\s*weak\s*\)\s*\))"
        r"((?:u32_t|uint32_t|unsigned\s+int|unsigned\s+long|sys_prot_t|void|int)\s+"
        r"(sys_now|sys_arch_protect|sys_arch_unprotect|sys_jiffies)\s*\([^;{}]*\)\s*\{)",
        flags=re.MULTILINE,
    )
    weak_total = 0
    for search_dir in (ROOT / "lib" / "rndis", ROOT / "lib" / "lwip-port", ROOT / "lib" / "httpd", ROOT / "src"):
        if not search_dir.is_dir():
            continue
        for src in sorted(search_dir.rglob("*")):
            if src.suffix not in (".c", ".cpp"):
                continue
            text = src.read_text(encoding="utf-8", errors="ignore")
            if not any(sym in text for sym in ("sys_now", "sys_arch_protect", "sys_arch_unprotect", "sys_jiffies")):
                continue
            found_syms: list[str] = []

            def _mark_weak(match: re.Match) -> str:
                found_syms.append(match.group(3))
                return f"{match.group(1)}__attribute__((weak)) {match.group(2)}"

            updated = lwip_sys_re.sub(_mark_weak, text)
            if found_syms:
                src.write_text(updated, encoding="utf-8")
                weak_total += len(found_syms)
                print(f"[OK] Als weak markiert ({', '.join(found_syms)}) in: {src.as_posix()}")
    if weak_total == 0:
        print("[INFO] Keine zusaetzliche lwIP-Sys-Definition in lib/ oder src/ gefunden.")


def patch_gp2040aux() -> None:
    if not GP2040AUX_CPP.exists():
        raise FileNotFoundError(f"Pflichtdatei nicht gefunden: {GP2040AUX_CPP}")

    original = GP2040AUX_CPP.read_text(encoding="utf-8")
    updated = original

    if "addons/pico2w_ble_wifi.h" not in updated:
        inc_matches = list(re.finditer(r'^#include\s+"addons/[^"]+"\s*$', updated, flags=re.MULTILINE))
        if inc_matches:
            pos = inc_matches[-1].end()
            updated = updated[:pos] + '\n#include "addons/pico2w_ble_wifi.h"' + updated[pos:]
        else:
            updated = '#include "addons/pico2w_ble_wifi.h"\n' + updated

    if "Pico2WBleWifiAddon" not in updated:
        load_matches = list(
            re.finditer(
                r"^([ \t]*addons\.LoadAddon\s*\(\s*new\s+\w+\s*\(\s*\)\s*(,\s*[^)]+)?\)\s*;)",
                updated,
                flags=re.MULTILINE,
            )
        )
        if not load_matches:
            raise RuntimeError("Konnte keine addons.LoadAddon(...) Stelle in src/gp2040aux.cpp finden!")

        last_m = load_matches[-1]
        indent = re.match(r"^([ \t]*)", last_m.group(1)).group(1)
        extra_arg = last_m.group(2) or ""
        load_line = f"{indent}addons.LoadAddon(new Pico2WBleWifiAddon(){extra_arg});"
        pos = last_m.end()
        updated = updated[:pos] + "\n" + load_line + updated[pos:]

    if updated != original:
        GP2040AUX_CPP.write_text(updated, encoding="utf-8")
        print(f"[OK] Gepatcht: {GP2040AUX_CPP.as_posix()}")
    else:
        print(f"[INFO] Bereits im Zielzustand: {GP2040AUX_CPP.as_posix()}")


def patch_cmake() -> None:
    if not CMAKE_FILE.exists():
        raise FileNotFoundError(f"Pflichtdatei nicht gefunden: {CMAKE_FILE}")

    original = CMAKE_FILE.read_text(encoding="utf-8")
    updated = original

    # 1. Quelldatei neben src/addons/board_led.cpp eintragen
    if "src/addons/pico2w_ble_wifi.cpp" not in updated:
        new_text, count = re.subn(
            r"^([ \t]*src/addons/board_led\.cpp\s*)$",
            r"\1\n    src/addons/pico2w_ble_wifi.cpp",
            updated,
            count=1,
            flags=re.MULTILINE,
        )
        if count == 0:
            raise RuntimeError("Konnte src/addons/board_led.cpp in CMakeLists.txt nicht finden!")
        updated = new_text

    # 2. Target-Name und Link-Signatur (keyword PRIVATE vs plain) automatisch erkennen
    uses_project_var = "${PROJECT_NAME}" in updated
    target_ref = "${PROJECT_NAME}" if uses_project_var else "GP2040-CE"
    has_keyword_link = bool(
        re.search(
            r"target_link_libraries\s*\(\s*(?:\$\{PROJECT_NAME\}|GP2040-CE)\s+(?:PRIVATE|PUBLIC|INTERFACE)\b",
            updated,
        )
    )
    link_kw = "PRIVATE " if has_keyword_link else ""

    eeprom_bytes = detect_eeprom_size_bytes()
    eeprom_hex = f"0x{eeprom_bytes:X}"

    marker = "# [patch_ble_wifi] Pico 2 W WLAN + BTstack BLE"
    if marker not in updated:
        cmake_block = (
            f"\n{marker}\n"
            'set(WIFI_SSID "" CACHE STRING "Optional Wi-Fi SSID for Pico W / Pico 2 W")\n'
            'set(WIFI_PASSWORD "" CACHE STRING "Optional Wi-Fi Password for Pico W / Pico 2 W")\n'
            "\n"
            "if(PICO_CYW43_SUPPORTED)\n"
            f'    message(STATUS "GP2040-CE: Aktiviere Pico W / Pico 2 W WLAN (CYW43) + BTstack BLE (EEPROM-Reserve: {eeprom_hex})")\n'
            f"    target_compile_definitions({target_ref} PRIVATE\n"
            "        GP2040_ENABLE_PICO2W_BLE_WIFI=1\n"
            "        PICO_FLASH_BANK_TOTAL_SIZE=0x2000\n"
            f'        "PICO_FLASH_BANK_STORAGE_OFFSET=(PICO_FLASH_SIZE_BYTES-{eeprom_hex}-0x2000)"\n'
            "    )\n"
            f"    target_link_libraries({target_ref} {link_kw}\n"
            "        pico_cyw43_arch_lwip_poll\n"
            "        pico_btstack_ble\n"
            "        pico_btstack_cyw43\n"
            "    )\n"
            "endif()\n"
        )

        m_extra = re.search(r"^[ \t]*pico_add_extra_outputs\s*\(", updated, flags=re.MULTILINE)
        if m_extra:
            updated = updated[: m_extra.start()] + cmake_block + "\n" + updated[m_extra.start() :]
        else:
            updated = updated.rstrip() + "\n" + cmake_block

    if updated != original:
        CMAKE_FILE.write_text(updated, encoding="utf-8")
        print(
            f"[OK] Gepatcht: {CMAKE_FILE.as_posix()} "
            f"(EEPROM-Reserve={eeprom_hex}, link_kw='{link_kw.strip() or 'plain'}')"
        )
    else:
        print(f"[INFO] Bereits im Zielzustand: {CMAKE_FILE.as_posix()}")


def main() -> None:
    print("=== Patch: Pico 2 W WLAN + BTstack BLE gestartet ===")

    BTSTACK_CONFIG_H.parent.mkdir(parents=True, exist_ok=True)
    BTSTACK_CONFIG_H.write_text(BTSTACK_CONFIG_CONTENT, encoding="utf-8")
    print(f"[OK] Geschrieben: {BTSTACK_CONFIG_H.as_posix()}")

    write_wifi_secrets_header()

    ADDON_H.parent.mkdir(parents=True, exist_ok=True)
    ADDON_H.write_text(ADDON_H_CONTENT, encoding="utf-8")
    print(f"[OK] Geschrieben: {ADDON_H.as_posix()}")

    guard_inc, guard_stmt = detect_config_mode_guard()
    ADDON_CPP.parent.mkdir(parents=True, exist_ok=True)
    ADDON_CPP.write_text(build_addon_cpp(guard_inc, guard_stmt), encoding="utf-8")
    print(f"[OK] Geschrieben: {ADDON_CPP.as_posix()}")

    patch_lwip_port()
    patch_gp2040aux()
    patch_cmake()

    print("=== Patch: Pico 2 W WLAN + BTstack BLE abgeschlossen ===")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"::error::patch_ble_wifi.py fehlgeschlagen: {exc}", file=sys.stderr)
        sys.exit(1)
