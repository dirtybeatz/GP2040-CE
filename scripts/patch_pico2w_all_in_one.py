#!/usr/bin/env python3
"""
All-in-One Patcher fuer GP2040-CE (Raspberry Pi Pico 2 W / RP2350):
  1) 16 Makro-Slots, 30 Inputs, 64 KB EEPROM (0x3F0000-0x3FFFFF) & Web-UI
  2) BLE (BTstack) + WLAN (CYW43) als Core-1 Add-on
     - vollstaendige GPAddon-Schnittstelle (inkl. postprocess & reinit)
     - automatische Erkennung von AddonManager::LoadAddon (1 vs. 2 Argumente)
     - kollisionsfreie BTstack-Flash-Bank auf 0x3EE000
  3) lwIP __attribute__((weak)) Guards gegen Linker-Konflikte
  4) CMakeLists.txt Patch mit automatischer Plain/Keyword-Signatur-Erkennung
  5) Optionales Patch-05 EEPROM-Pruning (--enable-patch-05)
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys

CMAKE_MARKER_START = "# === GP2040_PICO2W_ALL_IN_ONE_PATCH_START ==="
CMAKE_MARKER_END = "# === GP2040_PICO2W_ALL_IN_ONE_PATCH_END ==="


def patch_file(path: pathlib.Path, transform, label: str) -> bool:
    if not path.exists():
        return False
    original = path.read_text(encoding="utf-8", errors="ignore")
    updated = transform(original)
    if updated != original:
        path.write_text(updated, encoding="utf-8")
        print(f"[PATCH] {label}: {path}")
        return True
    return False


# ---------------------------------------------------------------------------
# 1) 16 Makros, 64 KB EEPROM, Protobuf & Web-UI
# ---------------------------------------------------------------------------
def apply_16_macros_patch(
    root: pathlib.Path,
    max_slots: int,
    max_inputs: int,
    eeprom_bytes: int,
    min_web_buf: int,
) -> None:
    print(f"=== [1/4] 16-Makro- & EEPROM-Patch ({max_slots} Slots, {eeprom_bytes} B EEPROM) ===")

    # 1.1 proto/enums.proto -> GpioAction kollisionsfrei bis MACRO_BUTTON_<max_slots>
    enums_proto = root / "proto" / "enums.proto"

    def expand_gpio_action(txt: str) -> str:
        m = re.search(r"(enum\s+GpioAction\s*\{)(.*?)(\n\})", txt, flags=re.S)
        if not m:
            print("[WARN] enum GpioAction in proto/enums.proto nicht gefunden.")
            return txt
        head, body, tail = m.group(1), m.group(2), m.group(3)
        existing_tags = [int(x) for x in re.findall(r"=\s*(\d+)\s*;", body)]
        next_tag = (max(existing_tags) + 1) if existing_tags else 100

        additions = []
        for idx in range(1, max_slots + 1):
            sym = f"MACRO_BUTTON_{idx}"
            if not re.search(rf"\b{sym}\b", body):
                additions.append(f"    {sym} = {next_tag};")
                next_tag += 1

        if not additions:
            return txt
        new_body = body.rstrip() + "\n    // All-in-One 16-Macro Expansion\n" + "\n".join(additions)
        return txt[: m.start()] + head + new_body + tail + txt[m.end() :]

    patch_file(enums_proto, expand_gpio_action, "proto/enums.proto GpioAction")

    # 1.2 proto/config.proto & proto/config.options
    def patch_config_proto(txt: str) -> str:
        txt = re.sub(
            r"(repeated\s+Macro\s+macroList\s*=\s*\d+\s*\[[^\]]*?max_count\s*=\s*)\d+",
            rf"\g<1>{max_slots}",
            txt,
        )
        txt = re.sub(
            r"(repeated\s+MacroInput\s+macroInputs\s*=\s*\d+\s*\[[^\]]*?max_count\s*=\s*)\d+",
            rf"\g<1>{max_inputs}",
            txt,
        )
        return txt

    patch_file(root / "proto" / "config.proto", patch_config_proto, "proto/config.proto")

    def patch_config_options(txt: str) -> str:
        txt = re.sub(r"(MacroOptions\.macroList\s+max_count:)\d+", rf"\g<1>{max_slots}", txt)
        txt = re.sub(r"(Macro\.macroInputs\s+max_count:)\d+", rf"\g<1>{max_inputs}", txt)
        return txt

    patch_file(root / "proto" / "config.options", patch_config_options, "proto/config.options")

    # 1.3 C++ Makro-Limits (headers/addons/macro.h & src/addons/macro.cpp)
    def patch_macro_h(txt: str) -> str:
        txt = re.sub(r"(#define\s+MAX_MACRO_LIMIT\s+)\d+", rf"\g<1>{max_slots}", txt)
        txt = re.sub(r"(#define\s+MAX_MACRO_INPUT_LIMIT\s+)\d+", rf"\g<1>{max_inputs}", txt)
        return txt

    patch_file(root / "headers" / "addons" / "macro.h", patch_macro_h, "headers/addons/macro.h")

    def patch_macro_cpp(txt: str) -> str:
        if "MACRO_BUTTON_6" in txt and "MACRO_BUTTON_7" not in txt:
            m = re.search(
                r"(case\s+GpioAction::MACRO_BUTTON_6\s*:\s*[^\n]*\n(?:[^\n]*\n){0,4})",
                txt,
            )
            if m and "break;" in m.group(1):
                block = m.group(1)
                extra_cases = []
                for idx in range(7, max_slots + 1):
                    c = block.replace("MACRO_BUTTON_6", f"MACRO_BUTTON_{idx}")
                    c = re.sub(r"\b5\b", str(idx - 1), c)
                    extra_cases.append(c)
                txt = txt[: m.end()] + "".join(extra_cases) + txt[m.end() :]
            else:
                extras = ", ".join(
                    f"GpioAction::MACRO_BUTTON_{idx}" for idx in range(7, max_slots + 1)
                )
                txt = txt.replace(
                    "GpioAction::MACRO_BUTTON_6",
                    f"GpioAction::MACRO_BUTTON_6, {extras}",
                    1,
                )
        return txt

    patch_file(root / "src" / "addons" / "macro.cpp", patch_macro_cpp, "src/addons/macro.cpp")

    # 1.4 EEPROM_SIZE auf 64 KB (65536 Bytes) anheben
    eeprom_targets = list(root.rglob("FlashPROM.h")) + [root / "headers" / "storagemanager.h"]
    for target in eeprom_targets:
        patch_file(
            target,
            lambda t: re.sub(
                r"(#define\s+EEPROM_SIZE\s+)(?:0x[0-9A-Fa-f]+|\d+)",
                rf"\g<1>{eeprom_bytes}",
                t,
            ),
            f"EEPROM_SIZE={eeprom_bytes}",
        )

    # 1.5 WebConfig-Mindestpuffer (>= 65536 Bytes) absichern
    def bump_buffers(txt: str) -> str:
        return re.sub(
            r"(#define\s+(?:WEBCONFIG_BUFFER_SIZE|HTTP_POST_BUFFER_SIZE|MAX_JSON_BUFFER_SIZE)\s+)(\d+)",
            lambda m: m.group(1) + str(max(int(m.group(2)), min_web_buf)),
            txt,
        )

    for folder in (root / "headers", root / "src"):
        if folder.exists():
            for ext in ("*.h", "*.cpp"):
                for f in folder.rglob(ext):
                    patch_file(f, bump_buffers, f"WebConfig-Buffer>={min_web_buf}")

    # 1.6 Web-UI (www/src) fuer 16 Makro-Slots patchen
    www_src = root / "www" / "src"
    if www_src.exists():
        for ui_file in www_src.rglob("*.ts*"):
            if "Macro" in ui_file.name:
                patch_file(
                    ui_file,
                    lambda t: re.sub(
                        r"(Array\.from\(\s*\{\s*length\s*:\s*)6(\s*\})",
                        rf"\g<1>{max_slots}\g<2>",
                        re.sub(
                            r"(MAX_MACRO(?:_SLOTS|_LIMIT)?\s*=\s*)\d+",
                            rf"\g<1>{max_slots}",
                            t,
                        ),
                    ),
                    "Web-UI Macro Slots",
                )


# ---------------------------------------------------------------------------
# 2) BLE + WLAN (CYW43, BTstack, Core-1 Add-on, lwIP-Weak-Guards)
# ---------------------------------------------------------------------------
def apply_ble_wifi_patch(
    root: pathlib.Path,
    flash_offset: str,
    wifi_ssid: str,
    wifi_password: str,
) -> None:
    print(f"=== [2/4] BLE + WLAN Patch (Flash-Bank: {flash_offset}) ===")

    if not wifi_ssid:
        print("[WARN] WIFI_SSID ist leer – BLE aktiv, WLAN-Auto-Connect bleibt deaktiviert.")

    # 2.1 headers/wifi_credentials.h
    wifi_hdr = root / "headers" / "wifi_credentials.h"
    wifi_hdr.parent.mkdir(parents=True, exist_ok=True)
    wifi_cfg = 1 if wifi_ssid else 0
    wifi_hdr.write_text(
        "#ifndef GP2040_WIFI_CREDENTIALS_H_\n"
        "#define GP2040_WIFI_CREDENTIALS_H_\n\n"
        f"#define GP2040_WIFI_CONFIGURED {wifi_cfg}\n"
        f"#define GP2040_WIFI_SSID {json.dumps(wifi_ssid)}\n"
        f"#define GP2040_WIFI_PASSWORD {json.dumps(wifi_password)}\n\n"
        "#endif // GP2040_WIFI_CREDENTIALS_H_\n",
        encoding="utf-8",
    )
    print(f"[PATCH] Erstellt: {wifi_hdr} (WLAN konfiguriert: {bool(wifi_cfg)})")

    # 2.2 headers/btstack_config.h (mit #ifndef-Guards gegen SDK-CLI-Defines)
    btstack_hdr = root / "headers" / "btstack_config.h"
    btstack_hdr.write_text(
        "#ifndef GP2040_BTSTACK_CONFIG_H_\n"
        "#define GP2040_BTSTACK_CONFIG_H_\n\n"
        "#ifndef ENABLE_BLE\n"
        "#define ENABLE_BLE 1\n"
        "#endif\n"
        "#ifndef ENABLE_LE_PERIPHERAL\n"
        "#define ENABLE_LE_PERIPHERAL 1\n"
        "#endif\n"
        "#ifndef ENABLE_LOG_ERROR\n"
        "#define ENABLE_LOG_ERROR 1\n"
        "#endif\n"
        "#ifndef ENABLE_SOFTWARE_AES128\n"
        "#define ENABLE_SOFTWARE_AES128 1\n"
        "#endif\n"
        "#ifndef ENABLE_MICRO_ECC_FOR_LE_SECURE_CONNECTIONS\n"
        "#define ENABLE_MICRO_ECC_FOR_LE_SECURE_CONNECTIONS 1\n"
        "#endif\n\n"
        "#define HCI_OUTGOING_PRE_BUFFER_SIZE 4\n"
        "#define HCI_ACL_PAYLOAD_SIZE (1691 + 4)\n"
        "#define HCI_ACL_CHUNK_SIZE_ALIGNMENT 4\n"
        "#define HCI_RESET_RESEND_TIMEOUT_MS 1000\n\n"
        "#define MAX_NR_HCI_CONNECTIONS 2\n"
        "#define MAX_NR_GATT_CLIENTS 1\n"
        "#define MAX_NR_L2CAP_SERVICES 2\n"
        "#define MAX_NR_L2CAP_CHANNELS 2\n"
        "#define MAX_NR_SM_LOOKUP_ENTRIES 3\n"
        "#define MAX_NR_WHITELIST_ENTRIES 4\n"
        "#define MAX_NR_LE_DEVICE_DB_ENTRIES 4\n"
        "#define NVM_NUM_DEVICE_DB_ENTRIES 4\n"
        "#define MAX_ATT_DB_SIZE 512\n\n"
        "#define MAX_NR_CONTROLLER_ACL_BUFFERS 3\n"
        "#define MAX_NR_CONTROLLER_SCO_PACKETS 3\n"
        "#define ENABLE_HCI_CONTROLLER_TO_HOST_FLOW_CONTROL\n"
        "#define HCI_HOST_ACL_PACKET_LEN 1024\n"
        "#define HCI_HOST_ACL_PACKET_NUM 3\n"
        "#define HCI_HOST_SCO_PACKET_LEN 120\n"
        "#define HCI_HOST_SCO_PACKET_NUM 3\n\n"
        "#define HAVE_EMBEDDED_TIME_MS\n"
        "#define HAVE_ASSERT\n\n"
        "#endif // GP2040_BTSTACK_CONFIG_H_\n",
        encoding="utf-8",
    )
    print(f"[PATCH] Erstellt: {btstack_hdr}")

    # 2.3 Core-1 Add-on (vollstaendige GPAddon-Schnittstelle inkl. postprocess & reinit)
    addon_h = root / "headers" / "addons" / "ble_wifi.h"
    addon_h.write_text(
        "#ifndef GP2040_BLE_WIFI_ADDON_H_\n"
        "#define GP2040_BLE_WIFI_ADDON_H_\n\n"
        "#include \"gpaddon.h\"\n"
        "#include <cstdint>\n"
        "#include <string>\n\n"
        "#define BleWifiName \"BleWifi\"\n\n"
        "class BleWifiAddon : public GPAddon {\n"
        "public:\n"
        "    bool available() override;\n"
        "    void setup() override;\n"
        "    void preprocess() override {}\n"
        "    void process() override;\n"
        "    void postprocess(bool isSent) override { (void)isSent; }\n"
        "    void reinit() override {}\n"
        "    std::string name() override { return BleWifiName; }\n"
        "private:\n"
        "    bool cyw43Ready = false;\n"
        "    bool wifiStarted = false;\n"
        "    uint32_t lastReconnectAttemptMs = 0;\n"
        "};\n\n"
        "#endif // GP2040_BLE_WIFI_ADDON_H_\n",
        encoding="utf-8",
    )

    addon_cpp = root / "src" / "addons" / "ble_wifi.cpp"
    addon_cpp.write_text(
        "#include \"addons/ble_wifi.h\"\n"
        "#include \"wifi_credentials.h\"\n\n"
        "#if defined(ENABLE_BLUETOOTH) && defined(PICO_CYW43_SUPPORTED)\n"
        "#include \"pico/stdlib.h\"\n"
        "#include \"pico/cyw43_arch.h\"\n"
        "#include \"btstack.h\"\n\n"
        "static const uint8_t kBleAdvData[] = {\n"
        "    0x02, BLUETOOTH_DATA_TYPE_FLAGS, 0x06,\n"
        "    0x11, BLUETOOTH_DATA_TYPE_COMPLETE_LOCAL_NAME,\n"
        "    'G','P','2','0','4','0','-','C','E',' ','P','i','c','o','2','W'\n"
        "};\n\n"
        "static btstack_packet_callback_registration_t hciEventCb;\n\n"
        "static void ble_wifi_packet_handler(uint8_t packet_type, uint16_t channel, uint8_t *packet, uint16_t size) {\n"
        "    (void)channel;\n"
        "    (void)size;\n"
        "    if (packet_type != HCI_EVENT_PACKET) return;\n"
        "    if (hci_event_packet_get_type(packet) == BTSTACK_EVENT_STATE) {\n"
        "        if (btstack_event_state_get_state(packet) == HCI_STATE_WORKING) {\n"
        "            bd_addr_t null_addr = {0};\n"
        "            gap_advertisements_set_params(0x0030, 0x0060, 0, 0, null_addr, 0x07, 0x00);\n"
        "            gap_advertisements_set_data(sizeof(kBleAdvData), const_cast<uint8_t*>(kBleAdvData));\n"
        "            gap_advertisements_enable(1);\n"
        "        }\n"
        "    }\n"
        "}\n"
        "#endif\n\n"
        "bool BleWifiAddon::available() {\n"
        "#if defined(ENABLE_BLUETOOTH) && defined(PICO_CYW43_SUPPORTED)\n"
        "    return true;\n"
        "#else\n"
        "    return false;\n"
        "#endif\n"
        "}\n\n"
        "void BleWifiAddon::setup() {\n"
        "#if defined(ENABLE_BLUETOOTH) && defined(PICO_CYW43_SUPPORTED)\n"
        "    if (cyw43_arch_init() != 0) {\n"
        "        cyw43Ready = false;\n"
        "        return;\n"
        "    }\n"
        "    cyw43Ready = true;\n\n"
        "    l2cap_init();\n"
        "    sm_init();\n"
        "    hciEventCb.callback = &ble_wifi_packet_handler;\n"
        "    hci_add_event_handler(&hciEventCb);\n"
        "    hci_power_control(HCI_POWER_ON);\n\n"
        "#if GP2040_WIFI_CONFIGURED\n"
        "    cyw43_arch_enable_sta_mode();\n"
        "    cyw43_arch_wifi_connect_async(\n"
        "        GP2040_WIFI_SSID,\n"
        "        GP2040_WIFI_PASSWORD,\n"
        "        CYW43_AUTH_WPA2_AES_PSK\n"
        "    );\n"
        "    wifiStarted = true;\n"
        "    lastReconnectAttemptMs = to_ms_since_boot(get_absolute_time());\n"
        "#endif\n"
        "#endif\n"
        "}\n\n"
        "void BleWifiAddon::process() {\n"
        "#if defined(ENABLE_BLUETOOTH) && defined(PICO_CYW43_SUPPORTED)\n"
        "    if (!cyw43Ready) return;\n"
        "    cyw43_arch_poll();\n\n"
        "#if GP2040_WIFI_CONFIGURED\n"
        "    uint32_t now = to_ms_since_boot(get_absolute_time());\n"
        "    if (wifiStarted && (now - lastReconnectAttemptMs) > 15000u) {\n"
        "        int status = cyw43_tcpip_link_status(&cyw43_state, CYW43_ITF_STA);\n"
        "        if (status != CYW43_LINK_UP && status != CYW43_LINK_JOIN && status != CYW43_LINK_NOIP) {\n"
        "            cyw43_arch_wifi_connect_async(\n"
        "                GP2040_WIFI_SSID,\n"
        "                GP2040_WIFI_PASSWORD,\n"
        "                CYW43_AUTH_WPA2_AES_PSK\n"
        "            );\n"
        "        }\n"
        "        lastReconnectAttemptMs = now;\n"
        "    }\n"
        "#endif\n"
        "#endif\n"
        "}\n",
        encoding="utf-8",
    )
    print(f"[PATCH] Erstellt: {addon_h} & {addon_cpp}")

    # 2.4 Core-1 Add-on in src/gp2040aux.cpp registrieren (1- vs. 2-Argument-Signatur erkennen)
    addon_mgr_h = root / "headers" / "addonmanager.h"
    use_two_args = False
    if addon_mgr_h.exists():
        mgr_txt = addon_mgr_h.read_text(encoding="utf-8", errors="ignore")
        use_two_args = bool(re.search(r"LoadAddon\s*\(\s*GPAddon\s*\*\s*[^,)]*,", mgr_txt))

    load_call = (
        "addons.LoadAddon(new BleWifiAddon(), CORE1_LOOP);"
        if use_two_args
        else "addons.LoadAddon(new BleWifiAddon());"
    )

    def register_aux(txt: str) -> str:
        if "GP2040_BLE_WIFI_PATCH" in txt:
            return re.sub(
                r"addons\.LoadAddon\(\s*new\s+BleWifiAddon\(\)[^;]*;",
                load_call,
                txt,
            )
        txt = '#include "addons/ble_wifi.h" // GP2040_BLE_WIFI_PATCH\n' + txt
        m = re.search(r"(void\s+GP2040Aux::setup\s*\(\s*\)\s*\{)", txt)
        if m:
            inject = f"\n    {load_call} // GP2040_BLE_WIFI_PATCH\n"
            return txt[: m.end()] + inject + txt[m.end() :]
        return txt

    patch_file(root / "src" / "gp2040aux.cpp", register_aux, f"Core-1 BleWifiAddon ({load_call})")

    # 2.5 lwIP-Symbol-Konflikte als __attribute__((weak)) markieren
    weak_syms = ("sys_now", "lwip_init", "sys_check_timeouts")

    def add_weak_guards(txt: str) -> str:
        for sym in weak_syms:
            pattern = (
                rf"(?m)^(?!.*__attribute__\(\(weak\)\))"
                rf"(\s*(?:uint32_t|u32_t|void)\s+{sym}\s*\([^;]*\)\s*\{{)"
            )
            txt = re.sub(pattern, r"__attribute__((weak)) \1", txt)
        return txt

    for net_dir in (root / "lib" / "networking", root / "lib" / "lwip-port"):
        if net_dir.exists():
            for ext in ("*.c", "*.cpp"):
                for f in net_dir.rglob(ext):
                    patch_file(f, add_weak_guards, "lwIP weak-Guard")


# ---------------------------------------------------------------------------
# 3) CMakeLists.txt mit automatischer Plain/Keyword-Signatur-Erkennung
# ---------------------------------------------------------------------------
def detect_plain_tll(cmake_txt: str, target_names: set[str]) -> bool:
    """Gibt True zurueck, wenn mindestens ein target_link_libraries() ohne Keyword genutzt wird."""
    pattern = re.compile(r"target_link_libraries\s*\(\s*([^\s\)]+)(.*?)\)", re.S)
    for m in pattern.finditer(cmake_txt):
        tgt = m.group(1).strip()
        if tgt not in target_names:
            continue
        body = re.sub(r"#[^\n]*", "", m.group(2)).strip()
        if not body:
            continue
        if body.split()[0] not in ("PRIVATE", "PUBLIC", "INTERFACE"):
            return True
    return False


def apply_cmake_patch(root: pathlib.Path, flash_offset: str, eeprom_bytes: int) -> None:
    print("=== [3/4] CMakeLists.txt Patch (Plain/Keyword-Signatur-Auto-Check) ===")
    cmake_file = root / "CMakeLists.txt"
    if not cmake_file.exists():
        sys.exit("[ERROR] CMakeLists.txt nicht gefunden!")

    txt = cmake_file.read_text(encoding="utf-8", errors="ignore")

    # Vorherigen Block dieses Skripts sauber entfernen (Idempotenz)
    txt = re.sub(
        rf"\n?{re.escape(CMAKE_MARKER_START)}.*?{re.escape(CMAKE_MARKER_END)}\n?",
        "\n",
        txt,
        flags=re.S,
    )

    m_exe = re.search(r"add_executable\s*\(\s*([^\s\)]+)", txt)
    target_name = m_exe.group(1) if m_exe else "${PROJECT_NAME}"
    candidate_targets = {target_name, "${PROJECT_NAME}", "GP2040-CE"}

    use_plain = detect_plain_tll(txt, candidate_targets)
    tll_keyword = "" if use_plain else " PRIVATE"
    sig_mode = "PLAIN (ohne PRIVATE/PUBLIC)" if use_plain else "KEYWORD (mit PRIVATE)"
    print(f"[CMake] Target='{target_name}' | Erkannte Signatur: {sig_mode}")

    # Sicherheitsnetz: eventuell vorhandene widerspruechliche Keywords bereinigen
    if use_plain:
        for tgt in candidate_targets:
            txt = re.sub(
                rf"(target_link_libraries\s*\(\s*{re.escape(tgt)})\s+(?:PRIVATE|PUBLIC|INTERFACE)\b",
                r"\1",
                txt,
            )

    block = f"""
{CMAKE_MARKER_START}
option(ENABLE_BLUETOOTH "Enable BLE + CYW43 Wi-Fi support on Pico 2 W" OFF)
set(PICO_FLASH_BANK_STORAGE_OFFSET "{flash_offset}" CACHE STRING "BTstack TLV flash bank offset below EEPROM")
if(ENABLE_BLUETOOTH AND PICO_BOARD STREQUAL "pico2_w")
    target_sources({target_name} PRIVATE src/addons/ble_wifi.cpp)
    target_include_directories({target_name} PRIVATE ${{CMAKE_CURRENT_LIST_DIR}}/headers)
    target_compile_definitions({target_name} PRIVATE
        ENABLE_BLUETOOTH=1
        PICO_CYW43_SUPPORTED=1
        PICO_FLASH_BANK_STORAGE_OFFSET=${{PICO_FLASH_BANK_STORAGE_OFFSET}}
        CYW43_LWIP=1
        EEPROM_SIZE={eeprom_bytes}
    )
    target_link_libraries({target_name}{tll_keyword}
        pico_cyw43_arch_lwip_poll
        pico_btstack_ble
        pico_btstack_cyw43
    )
    target_link_options({target_name} PRIVATE -Wl,--allow-multiple-definition)
endif()
{CMAKE_MARKER_END}
"""

    updated = txt.rstrip() + "\n" + block
    cmake_file.write_text(updated, encoding="utf-8")
    print(f"[PATCH] CMakeLists.txt aktualisiert (Offset={flash_offset}, EEPROM={eeprom_bytes})")

    # Abschliessender Selbsttest gegen gemischte target_link_libraries-Signaturen
    pattern = re.compile(r"target_link_libraries\s*\(\s*([^\s\)]+)(.*?)\)", re.S)
    found_plain = False
    found_kw = False
    for m in pattern.finditer(updated):
        if m.group(1).strip() in candidate_targets:
            body = re.sub(r"#[^\n]*", "", m.group(2)).strip()
            if not body:
                continue
            if body.split()[0] in ("PRIVATE", "PUBLIC", "INTERFACE"):
                found_kw = True
            else:
                found_plain = True

    if found_plain and found_kw:
        sys.exit("[ERROR] Gemischte target_link_libraries-Signaturen in CMakeLists.txt erkannt!")
    print("[OK] CMakeLists.txt Signatur-Selbsttest bestanden.")


# ---------------------------------------------------------------------------
# 4) Optional: Patch 05 (EEPROM-Pruning ungenutzter Add-ons)
# ---------------------------------------------------------------------------
def apply_patch_05(root: pathlib.Path, board_config: str) -> None:
    print(f"=== [4/4] Patch 05 (EEPROM-Pruning fuer {board_config}) ===")
    board_cfg = root / "configs" / board_config / "BoardConfig.h"
    if not board_cfg.exists():
        print(f"[WARN] {board_cfg} nicht gefunden – Pruning uebersprungen.")
        return

    disable_flags = [
        "WII_EXTENSION_ENABLED",
        "SNES_PAD_ENABLED",
        "KEYBOARD_HOST_ENABLED",
        "BUZZER_ENABLED",
        "ROTARY_ENCODER_ENABLED",
        "REACTIVE_LED_ENABLED",
        "HE_TRIGGER_ENABLED",
    ]

    def prune(txt: str) -> str:
        additions = []
        for flag in disable_flags:
            if re.search(rf"#define\s+{flag}\b", txt):
                txt = re.sub(rf"(#define\s+{flag}\s+)\d+", r"\g<1>0", txt)
            else:
                additions.append(f"#define {flag} 0")
        if additions:
            txt = txt.rstrip() + "\n// Patch 05 EEPROM-Pruning\n" + "\n".join(additions) + "\n"
        return txt

    patch_file(board_cfg, prune, f"Patch 05 Pruning ({board_config})")


def main() -> int:
    parser = argparse.ArgumentParser(description="GP2040-CE Pico 2 W All-in-One Patcher")
    parser.add_argument("--root", default=".", help="GP2040-CE Quellverzeichnis (Standard: .)")
    parser.add_argument("--board", default="Pico2W", help="BoardConfig-Ordner (Standard: Pico2W)")
    parser.add_argument("--slots", type=int, default=16, help="Anzahl Makro-Slots (Standard: 16)")
    parser.add_argument("--max-inputs", type=int, default=30, help="Max. Inputs pro Makro (Standard: 30)")
    parser.add_argument("--eeprom-bytes", type=int, default=65536, help="EEPROM-Groesse in Bytes")
    parser.add_argument("--min-webconfig-buffer", type=int, default=65536, help="WebConfig-Mindestpuffer")
    parser.add_argument("--flash-offset", default="0x3EE000", help="BTstack TLV Flash-Offset")
    parser.add_argument("--wifi-ssid", default=os.environ.get("WIFI_SSID", ""), help="WLAN SSID")
    parser.add_argument("--wifi-password", default=os.environ.get("WIFI_PASSWORD", ""), help="WLAN Passwort")
    parser.add_argument(
        "--enable-patch-05",
        action="store_true",
        default=os.environ.get("ENABLE_PATCH_05", "").lower() == "true",
        help="Optionales EEPROM-Pruning aktivieren",
    )
    args = parser.parse_args()

    root = pathlib.Path(args.root).resolve()
    if not (root / "CMakeLists.txt").exists():
        sys.exit(f"[ERROR] Kein GP2040-CE Root-Verzeichnis unter: {root}")

    apply_16_macros_patch(
        root=root,
        max_slots=args.slots,
        max_inputs=args.max_inputs,
        eeprom_bytes=args.eeprom_bytes,
        min_web_buf=args.min_webconfig_buffer,
    )
    apply_ble_wifi_patch(
        root=root,
        flash_offset=args.flash_offset,
        wifi_ssid=args.wifi_ssid,
        wifi_password=args.wifi_password,
    )
    apply_cmake_patch(
        root=root,
        flash_offset=args.flash_offset,
        eeprom_bytes=args.eeprom_bytes,
    )
    if args.enable_patch_05:
        apply_patch_05(root=root, board_config=args.board)
    else:
        print("=== [4/4] Patch 05 uebersprungen (nicht aktiviert) ===")

    print("[DONE] Alle Pico 2 W Patches erfolgreich angewendet.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
