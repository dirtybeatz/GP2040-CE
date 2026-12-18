#!/usr/bin/env python3
"""
patch_ble_wifi.py - Automatisierter Bluetooth-Patch (BTstack, ohne WLAN) fuer
GP2040-CE auf dem Raspberry Pi Pico 2 W (RP2350 / CYW43439).

Aufgaben (alle Schritte sind idempotent):
  1. Erzeugt configs/Pico2W/btstack_config.h (BLE/Classic, CYW43 Flow-Control).
  2. Erzeugt configs/Pico2W/controller.gatt (minimales GATT-Profil fuer BLE).
  3. Erzeugt optional das Core-1-Add-on Pico2WBleWifiAddon (.h/.cpp) rein fuer
     Bluetooth/BLE-Advertising (ohne WLAN) und registriert es in src/gp2040aux.cpp.
  4. Fuegt den CMake-Block fuer CYW43 (pico_cyw43_arch_none, ohne lwIP/WLAN) +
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

BTSTACK_CONFIG_TEMPLATE = """#ifndef _PICO_BTSTACK_BTSTACK_CONFIG_H
#define _PICO_BTSTACK_BTSTACK_CONFIG_H

// Logging (INFO/HEXDUMP fuer geringe Input-Latenz deaktiviert lassen)
#define ENABLE_LOG_ERROR
// #define ENABLE_LOG_INFO
// #define ENABLE_PRINTF_HEXDUMP

// BLE-Features (Standard fuer Controller / GATT-Peripheral)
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

// Feste Groesse fuer die GATT/ATT-Datenbank
#define MAX_ATT_DB_SIZE 512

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
    return f"""// Minimales GATT-Profil fuer Pico 2 W (kompatibel mit BTstack compile_gatt.py)
PRIMARY_SERVICE, GAP_SERVICE
CHARACTERISTIC, GAP_DEVICE_NAME, READ, "{safe_name}"

PRIMARY_SERVICE, GATT_SERVICE
CHARACTERISTIC, GATT_DATABASE_HASH, READ,

// Device Information Service (0x180A)
PRIMARY_SERVICE, 180A
CHARACTERISTIC, 2A29, READ, "GP2040-CE"
CHARACTERISTIC, 2A24, READ, "Pico2W"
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

class Pico2WBleWifiAddon : public GPAddon {{
public:
    virtual bool available() override;
    virtual void setup() override;
    virtual void process() override;{opt_block}
    virtual std::string name() override {{ return Pico2WBleWifiName; }}

private:
    bool cyw43Ready = false;

    void setupBluetooth();
}};

#endif // _PICO2W_BLE_WIFI_ADDON_H_
"""


def build_addon_cpp(device_name: str) -> str:
    safe_name = device_name.replace("\\", "\\\\").replace('"', '\\"').strip() or "GP2040-Pico2W"
    return f"""#include "addons/pico2w_ble_wifi.h"

#include <algorithm>
#include <cstring>

#ifdef PICO_CYW43_SUPPORTED
#include "pico/cyw43_arch.h"
#endif

#if defined(PICO_CYW43_SUPPORTED) && defined(CYW43_ENABLE_BLUETOOTH) && (CYW43_ENABLE_BLUETOOTH == 1)
#include "btstack.h"
#if defined(ENABLE_BLE)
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

#if defined(PICO_CYW43_SUPPORTED) && defined(CYW43_ENABLE_BLUETOOTH) && (CYW43_ENABLE_BLUETOOTH == 1) && defined(ENABLE_BLE)
btstack_packet_callback_registration_t hciCallbackReg;
uint8_t bleAdvData[31] = {{0}};
uint8_t bleAdvDataLen = 0;

void buildBleAdvData() {{
    // Flags: LE General Discoverable (0x02) + BR/EDR Not Supported (0x04)
    bleAdvData[0] = 0x02;
    bleAdvData[1] = BLUETOOTH_DATA_TYPE_FLAGS;
    bleAdvData[2] = 0x06;

    const size_t rawLen = std::strlen(BLE_DEVICE_NAME);
    // Max. 31 Bytes Legacy Advertising: 3 Bytes Flags + 2 Bytes Header = 26 Bytes Name
    const uint8_t nameLen = static_cast<uint8_t>(std::min<size_t>(rawLen, sizeof(bleAdvData) - 5));

    bleAdvData[3] = static_cast<uint8_t>(nameLen + 1);
    bleAdvData[4] = BLUETOOTH_DATA_TYPE_COMPLETE_LOCAL_NAME;
    std::memcpy(&bleAdvData[5], BLE_DEVICE_NAME, nameLen);

    bleAdvDataLen = static_cast<uint8_t>(5 + nameLen);
}}

void startBleAdvertising() {{
    uint16_t advIntMin = 0x0050; // 50 ms
    uint16_t advIntMax = 0x00A0; // 100 ms
    uint8_t advType = 0;         // ADV_IND (connectable undirected)
    bd_addr_t nullAddr = {{0}};

    gap_advertisements_set_params(advIntMin, advIntMax, advType, 0, nullAddr, 0x07, 0x00);
    gap_advertisements_set_data(bleAdvDataLen, bleAdvData);
    gap_advertisements_enable(1);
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
                startBleAdvertising();
            }}
            break;
        case HCI_EVENT_DISCONNECTION_COMPLETE:
            startBleAdvertising();
            break;
        default:
            break;
    }}
}}
#endif

}} // namespace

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

    setupBluetooth();
#endif
}}

void Pico2WBleWifiAddon::process() {{
    // BTstack laeuft ueber pico_btstack_cyw43 im Background-Async-Context
}}

void Pico2WBleWifiAddon::setupBluetooth() {{
#if defined(PICO_CYW43_SUPPORTED) && defined(CYW43_ENABLE_BLUETOOTH) && (CYW43_ENABLE_BLUETOOTH == 1)
    l2cap_init();
#if defined(ENABLE_BLE)
    sm_init();
    sm_set_io_capabilities(IO_CAPABILITY_NO_INPUT_NO_OUTPUT);
#if defined(PICO2W_HAVE_GATT_DB)
    att_server_init(profile_data, nullptr, nullptr);
#endif
    buildBleAdvData();
    hciCallbackReg.callback = &hciPacketHandler;
    hci_add_event_handler(&hciCallbackReg);
#endif
    hci_power_control(HCI_POWER_ON);
#endif
}}
"""


def build_cmake_block(
    board_dir_rel: str, flash_offset: str, flash_size: int, add_addon_source: bool
) -> str:
    addon_source_block = ""
    if add_addon_source:
        addon_source_block = """  if(EXISTS "${CMAKE_CURRENT_LIST_DIR}/src/addons/pico2w_ble_wifi.cpp")
    target_sources(${PROJECT_NAME} PRIVATE
      ${CMAKE_CURRENT_LIST_DIR}/src/addons/pico2w_ble_wifi.cpp
    )
  endif()

"""

    return f"""{CMAKE_MARKER_START}
option(ENABLE_BLUETOOTH "Bluetooth (CYW43439 / BTstack) aktivieren" OFF)
set(BT_MODE "ble" CACHE STRING "Bluetooth-Modus: ble, classic oder both")
set(BT_FLASH_BANK_OFFSET "{flash_offset}" CACHE STRING "Flash-Offset fuer BTstack Pairing-Bank (4 MB Pico 2 W)")
set(BT_FLASH_BANK_SIZE "{flash_size}" CACHE STRING "Groesse der BTstack Pairing-Bank in Bytes (2 x 4 KB Sektoren)")

if(PICO_BOARD STREQUAL "pico2_w")
{addon_source_block}  # Reiner CYW43-Treiber ohne lwIP/WLAN-Stack (CYW43_LWIP=0)
  target_link_libraries(${{PROJECT_NAME}} PRIVATE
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

    target_link_libraries(${{PROJECT_NAME}} PRIVATE
      pico_btstack_cyw43
    )

    if(BT_MODE STREQUAL "ble" OR BT_MODE STREQUAL "both")
      target_link_libraries(${{PROJECT_NAME}} PRIVATE pico_btstack_ble)
    elseif(NOT BT_MODE STREQUAL "classic")
      message(FATAL_ERROR "Ungueltiger BT_MODE='${{BT_MODE}}'. Erlaubt: ble, classic, both.")
    endif()

    if(BT_MODE STREQUAL "classic" OR BT_MODE STREQUAL "both")
      target_link_libraries(${{PROJECT_NAME}} PRIVATE pico_btstack_classic)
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
    block = build_cmake_block(
        board_dir_rel=board_dir_rel.replace("\\", "/"),
        flash_offset=flash_offset,
        flash_size=flash_size,
        add_addon_source=add_addon_source,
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
    print(f"[OK]   {tag}: CMakeLists.txt (BLE-only, BT Flash-Offset={flash_offset}, Groesse={flash_size} B)")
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
        description="Patcht GP2040-CE fuer reines BTstack Bluetooth (ohne WLAN) auf dem Pico 2 W."
    )
    parser.add_argument("--root", default=None, help="Pfad zum Repository-Root (Standard: automatisch erkannt).")
    parser.add_argument("--board-dir", default="configs/Pico2W", help="Relativer Board-Konfigurationsordner.")
    parser.add_argument("--flash-offset", type=validate_hex_offset, default="0x3EE000", help="Flash-Offset der BTstack-Pairing-Bank.")
    parser.add_argument("--flash-size", type=int, default=8192, help="Groesse der BTstack-Pairing-Bank in Bytes.")
    parser.add_argument("--device-name", default="GP2040-Pico2W", help="BLE-Advertising- und GAP-Geraetename.")
    parser.add_argument("--skip-addon", action="store_true", help="Kein Add-on erzeugen/registrieren.")
    parser.add_argument("--skip-lwip-weak", action="store_true", help="Kompatibilitaets-Flag (nicht mehr noetig bei pico_cyw43_arch_none).")
    parser.add_argument("--dry-run", action="store_true", help="Zeigt geplante Aenderungen an, ohne Dateien zu schreiben.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    if args.flash_size < 8192 or args.flash_size % 4096 != 0:
        print("[FEHLER] --flash-size muss mindestens 8192 und ein Vielfaches von 4096 sein.", file=sys.stderr)
        return 1

    root = detect_repo_root(args.root)
    board_dir = root / args.board_dir

    print(f"=== Pico 2 W BLE-Only Patch ({'DRY-RUN' if args.dry_run else 'LIVE'}) ===")
    print(f"Repo-Root : {root}")
    print(f"Board-Dir : {args.board_dir}")
    print(f"BT-Flash  : {args.flash_offset} ({args.flash_size} Bytes)")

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
            build_addon_cpp(args.device_name),
            root,
            args.dry_run,
        )
        patch_gp2040aux(root, args.dry_run)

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
