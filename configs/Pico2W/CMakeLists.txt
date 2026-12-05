# === PICO2W_BLE_WIFI_PATCH_START ===
option(ENABLE_BLUETOOTH "Bluetooth (CYW43439 / BTstack) aktivieren" OFF)
set(BT_MODE "ble" CACHE STRING "Bluetooth-Modus: ble, classic oder both")
set(BT_FLASH_BANK_OFFSET "0x3F0000" CACHE STRING "Flash-Offset fuer BTstack Pairing-Bank (4 MB Pico 2 W)")
set(BT_FLASH_BANK_SIZE "8192" CACHE STRING "Groesse der BTstack Pairing-Bank in Bytes (2 x 4 KB Sektoren)")

if(PICO_BOARD STREQUAL "pico2_w")
  # WLAN + Hintergrund-Kontext (erforderlich fuer gleichzeitiges WLAN + Bluetooth)
  target_link_libraries(${PROJECT_NAME} PRIVATE
    pico_cyw43_arch_lwip_threadsafe_background
  )

  # WLAN-Zugangsdaten aus Umgebungsvariablen (GitHub Secrets) uebernehmen
  if(DEFINED ENV{WIFI_SSID} AND NOT "$ENV{WIFI_SSID}" STREQUAL "")
    target_compile_definitions(${PROJECT_NAME} PRIVATE
      WIFI_SSID="$ENV{WIFI_SSID}"
      WIFI_PASSWORD="$ENV{WIFI_PASSWORD}"
    )
  endif()

  if(ENABLE_BLUETOOTH)
    if(NOT PICO_BTSTACK_PATH AND NOT TARGET pico_btstack_cyw43)
      message(FATAL_ERROR "BTstack-Submodul fehlt. Fuehre 'git -C $PICO_SDK_PATH submodule update --init lib/btstack lib/cyw43-driver' aus.")
    endif()

    target_include_directories(${PROJECT_NAME} PRIVATE
      ${CMAKE_CURRENT_LIST_DIR}/configs/Pico2W
    )

    target_compile_definitions(${PROJECT_NAME} PRIVATE
      CYW43_ENABLE_BLUETOOTH=1
      PICO_FLASH_BANK_STORAGE_OFFSET=${BT_FLASH_BANK_OFFSET}
      PICO_FLASH_BANK_TOTAL_SIZE=${BT_FLASH_BANK_SIZE}
    )

    target_link_libraries(${PROJECT_NAME} PRIVATE
      pico_btstack_cyw43
    )

    if(BT_MODE STREQUAL "ble" OR BT_MODE STREQUAL "both")
      target_link_libraries(${PROJECT_NAME} PRIVATE pico_btstack_ble)
    elseif(NOT BT_MODE STREQUAL "classic")
      message(FATAL_ERROR "Ungueltiger BT_MODE='${BT_MODE}'. Erlaubt: ble, classic, both.")
    endif()

    if(BT_MODE STREQUAL "classic" OR BT_MODE STREQUAL "both")
      target_link_libraries(${PROJECT_NAME} PRIVATE pico_btstack_classic)
    endif()

    # Optional: GATT-Header automatisch bauen, falls eine .gatt-Datei existiert
    set(PICO2W_GATT_FILE "${CMAKE_CURRENT_LIST_DIR}/configs/Pico2W/controller.gatt")
    if(EXISTS "${PICO2W_GATT_FILE}")
      pico_btstack_make_gatt_header(${PROJECT_NAME} PRIVATE "${PICO2W_GATT_FILE}")
    endif()
  endif()
endif()
# === PICO2W_BLE_WIFI_PATCH_END ===
