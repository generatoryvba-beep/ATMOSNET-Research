// SPDX-License-Identifier: MIT
// Copyright (c) 2026 IronAI Studio

// Waveshare ESP32-S3-RS485-CAN 32154 with an external receive-only front end.
#include <Arduino.h>
#include <driver/gpio.h>
#include <driver/uart.h>
#include <esp_rom_gpio.h>
#include <esp_timer.h>
#include <soc/gpio_sig_map.h>

#if !CONFIG_IDF_TARGET_ESP32S3 || !ARDUINO_USB_CDC_ON_BOOT || ARDUINO_USB_MODE != 1
#error "Use ESP32S3 Dev Module with USB CDC On Boot and Hardware CDC and JTAG."
#endif

namespace {
constexpr uart_port_t Bus = UART_NUM_1;
constexpr gpio_num_t Input = GPIO_NUM_2;
QueueHandle_t events;

void reportGap(const char *reason) {
  uart_flush_input(Bus);
  xQueueReset(events);
  Serial.printf("# gap %s\n", reason);
}

void printData(size_t remaining) {
  constexpr char Hex[] = "0123456789ABCDEF";
  uint8_t bytes[64];
  while (remaining > 0) {
    const size_t requested = remaining < sizeof(bytes) ? remaining : sizeof(bytes);
    const int count = uart_read_bytes(Bus, bytes, requested, 0);
    if (count <= 0) {
      reportGap("short read");
      return;
    }
    remaining -= count;
    char line[32 + 3 * sizeof(bytes)];
    size_t length = snprintf(line, sizeof(line), "%lld", (long long)esp_timer_get_time());
    for (int i = 0; i < count; ++i) {
      line[length++] = ' ';
      line[length++] = Hex[bytes[i] >> 4];
      line[length++] = Hex[bytes[i] & 15];
    }
    line[length++] = '\n';
    Serial.write(reinterpret_cast<const uint8_t *>(line), length);
  }
}
}  // namespace

void setup() {
  ESP_ERROR_CHECK(gpio_reset_pin(Input));
  ESP_ERROR_CHECK(gpio_set_direction(Input, GPIO_MODE_INPUT));
  esp_rom_gpio_connect_in_signal(Input, U1RXD_IN_IDX, false);

  uart_config_t config = {};
  config.baud_rate = 57600;
  config.data_bits = UART_DATA_8_BITS;
  config.parity = UART_PARITY_EVEN;
  config.stop_bits = UART_STOP_BITS_1;
  config.flow_ctrl = UART_HW_FLOWCTRL_DISABLE;
  config.source_clk = UART_SCLK_DEFAULT;
  ESP_ERROR_CHECK(uart_param_config(Bus, &config));
  ESP_ERROR_CHECK(uart_driver_install(Bus, 8192, 0, 64, &events, 0));
  ESP_ERROR_CHECK(uart_set_rx_timeout(Bus, 8));

  Serial.begin(115200);
  Serial.println("# ATMOSNET 57600 8E1 RX only");
}

void loop() {
  uart_event_t event;
  if (xQueueReceive(events, &event, pdMS_TO_TICKS(20)) != pdTRUE) return;

  switch (event.type) {
    case UART_DATA:
      printData(event.size);
      break;
    case UART_FIFO_OVF:
    case UART_BUFFER_FULL:
      reportGap("overflow");
      break;
    case UART_PARITY_ERR:
    case UART_FRAME_ERR:
    case UART_BREAK:
      reportGap("UART framing, parity or break");
      break;
    default:
      break;
  }
}
