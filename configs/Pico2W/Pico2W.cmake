set(PICO_BOARD pico2_w)
set(PICO_PLATFORM rp2350-arm-s)

# Erforderlich fuer Pico-SDK BTstack (hci_dump_embedded_stdout.c),
# auch falls btstack_config.h im Workflow ueberschrieben oder ueberschattet wird.
add_compile_definitions(ENABLE_PRINTF_HEXDUMP)
