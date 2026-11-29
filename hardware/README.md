# Receive-only wiring for Waveshare SKU 32154

The historical capture used the integrated receiver on Rev 2.2. This publication uses the Waveshare ESP32-S3-RS485-CAN 32154 with an **external, receive-only** RS485 front end through its exposed SH1.0 GPIO2 pin. The built-in RS485 and CAN terminals remain physically disconnected. The stock RS485 port supports transmission and has automatic direction control according to Waveshare. The receiver-only wiring is the hardware protection, including during reset and boot.

```text
ACD04 terminal 28 (A) ── differential pair ─┐
ACD04 terminal 29 (B) ── differential pair ─┤  Isolated receive-only
Verified bus reference ── isolated side ───┘  RS485 front end
                                               │ 3.3 V logic RO
                                               └──────────► GPIO2 (SH1.0)
                                              logic GND ── GND   (SH1.0)
                                                            Waveshare 32154
                                                            USB-C ► host
```

Use a high-impedance front end with no differential line driver. One implementation uses a MAX3280E on the bus side with an isolated 3.3 V supply and 100 nF local bypass capacitor. Its RO output goes through a unidirectional digital isolator from the bus side to the ESP32 side. Use a 3.3 V logic output with UART idle high. Reference the isolated input side to the documented bus-side signal reference while keeping it separate from USB and ESP32 ground across the isolation barrier. Check A/B polarity against the selected receiver's noninverting and inverting inputs. A/B labeling conventions vary.

Keep the tap stub short and retain the existing bus termination and bias. Use a receiver without additional termination or bias for a stub. Leave the ACD04 power terminals out of this circuit. On a separate bench, verify GPIO2 idle polarity, 57600 8E1 decoding, and unchanged A/B levels and traffic through power loss, power-up and reset. The published wiring has undergone design review and awaits physical validation.

- [ATMOS WG1000 wiring diagrams](https://www.atmos.eu/wp-content/uploads/2025/09/Navod-bezdrat-WG1000_EN.pdf)
- [Waveshare SKU, ports and SH1.0 pinout](https://docs.waveshare.com/ESP32-S3-RS485-CAN)
- [MAX3280E receiver data sheet](https://www.analog.com/media/en/technical-documentation/data-sheets/max3280e-max3284e.pdf)
