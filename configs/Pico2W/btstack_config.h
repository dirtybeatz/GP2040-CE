#ifndef _PICO_BTSTACK_BTSTACK_CONFIG_H
#define _PICO_BTSTACK_BTSTACK_CONFIG_H

// Logging (INFO fuer geringe Input-Latenz deaktiviert; HEXDUMP fuer Pico-SDK hci_dump_embedded_stdout erforderlich)
#define ENABLE_LOG_ERROR
// #define ENABLE_LOG_INFO
#define ENABLE_PRINTF_HEXDUMP

// BLE-Features (Standard fuer Controller / GATT-Peripheral)
#ifdef ENABLE_BLE
#define ENABLE_LE_PERIPHERAL
#define ENABLE_LE_SECURE_CONNECTIONS
#define ENABLE_LE_DATA_LENGTH_EXTENSION
// Bei Bedarf fuer Host-/Scanner-Betrieb aktivieren:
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

// Verbindungslimits (ohne malloc -> statische Tabellen)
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

// CYW43 Shared-Bus-Schutz (verhindert Overruns bei gleichzeitigem WLAN + BT)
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

// Pico-SDK HAL & Krypto (erforderlich fuer BLE Pairing / Secure Connections)
#define HAVE_EMBEDDED_TIME_MS
#define HAVE_ASSERT
#define HCI_RESET_RESEND_TIMEOUT_MS 1000
#define ENABLE_SOFTWARE_AES128
#define ENABLE_MICRO_ECC_FOR_LE_SECURE_CONNECTIONS

#endif // _PICO_BTSTACK_BTSTACK_CONFIG_H
