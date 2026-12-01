<p align="center">
  <a href="https://ironai.studio"><img src="assets/iron-ai-studio.svg" width="300" alt="IronAI Studio"></a>
</p>

<h1 align="center">ATMOSNET-Research</h1>

<p align="center"><strong>Niezależne badania protokołu</strong><br>
ATMOS ACD04 · ATMOSNET · RS485</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="https://ironai.studio/atmos-wifi/">ATMOS-WiFi na ironai.studio</a>
</p>

Niezależne badania nad protokołem RS485 ATMOSNET i regulatorem ogrzewania ATMOS ACD04. Autorem opracowania i właścicielem praw do własnego kodu, dokumentacji i opracowanych przykładów jest IronAI Studio. To niezależny projekt badawczy. Publikowane narzędzia nie są oficjalnym oprogramowaniem ATMOS.

## Najważniejsze wyniki

| Wynik | Podstawa |
| --- | --- |
| **53 kompletne ramki** | Oba CRC zweryfikowano w dwóch wcześniejszych zapisach pasywnych z transmisji 57600 bit/s, 8E1. |
| **608 rekordów ekranowych** | Odczytano je ze strumienia kierowanego na adres `000010`. |
| **12 kanałów temperatury** | Zidentyfikowano je na podstawie przechwyconych rekordów i tabel etykiet w firmware. |
| **4 wersje firmware** | Porównano AC16D 1.051, 1.061, 2.00 i 2.06.01 (2.06-SP5). |

Dokumentacja rozróżnia [obserwacje pasywne i wcześniejsze próby](docs/evidence.md), [ustalenia z analizy firmware](research/firmware.md) oraz [otwarte zagadnienia](research/open-questions.md). Opisuje [ramki, adresowanie i CRC](protocol/transport.md), [zegar i telemetrię temperatur](protocol/telemetry.md) oraz [odpytywanie WG1000](research/wg1000.md).

## Badania bramki offline — 1 grudnia 2026 r.

[Nowy publiczny pakiet badawczy](research/wg1000-offline-2026-12-01/README.md) zawiera model stanowy bramki w Pythonie, algorytmy CRC harmonogramów i stron nazw, logikę weryfikacji zapisu oraz interpreter Thumb-2 działający w pamięci.

- Syntetyczna synchronizacja listy 23 słów CRC, obejmująca 15 tygodni (105 bloków dni) i osiem stron nazw.
- Rozróżnienie potwierdzenia odbioru, świeżego odczytu zwrotnego i trwałości zmiany po restarcie.
- Odtwarzalne testy na publicznych zanonimizowanych przykładach i wektorach syntetycznych; przy publikacji zaliczono 12 testów offline.

Eksperymenty nie potwierdzają zgodności sprzętowej ani zachowania pamięci flash fizycznego regulatora. Model wykorzystuje celowo syntetyczny profil poleceń i nie ma interfejsu do komunikacji z urządzeniem. Pakiet nie zawiera prywatnych nagrań ani firmware producenta. Wcześniejsze wspólne badania prowadzono z Markiem Pilchem.

[Raport badawczy (EN)](research/wg1000-offline-2026-12-01/REPORT.md) · [Profil syntetyczny (EN)](research/wg1000-offline-2026-12-01/PROFILE.md)

## Uruchomienie dekodera

Uruchom polecenie z katalogu głównego repozytorium przy użyciu Pythona 3. Dekoder korzysta z biblioteki standardowej.

```sh
python protocol/decode.py captures/examples.jsonl
```

Dekoder wypisuje jeden obiekt JSON na ramkę. Pierwszy wiersz przedstawia zanonimizowane rozgłoszenie zegara. Przykładowa godzina 12:00:00 odpowiada 43 200 sekundom od północy.

```json
{"sequence": 1, "kind": 1, "address": "000000", "payload_length": 13, "rtc": {"date": "2016-01-02", "weekday": 6, "seconds": 43200, "reference": "000000"}}
```

Następny wiersz zawiera przykładową temperaturę wody kotłowej `WF` równą `42.5` °C. Aby dekodować zapis USB, dodaj `--usb` przed ścieżką pliku. [Pochodzenie próbek](captures/README.md) · [Format zapisu USB](firmware/README.md)

## Pasywny odbiornik

[Firmware](firmware/README.md) dla Waveshare ESP32-S3-RS485-CAN 32154 skompilowano lokalnie. **Konfiguracja sprzętowa pasywnego odbiornika nie została jeszcze zweryfikowana stanowiskowo.** [Schemat podłączenia](hardware/README.md) przewiduje osobny odbiornik RS485 bez nadajnika i wymaga fizycznego odłączenia wbudowanych zacisków RS485 płytki. [Zdjęcia modułu w dokumentacji Waveshare](https://docs.waveshare.com/ESP32-S3-RS485-CAN) · [Audyt publikacji](docs/audit.md)

## Licencje

© 2026 IronAI Studio. Własny kod udostępniono na licencji [MIT](LICENSE-MIT.txt), a własną dokumentację i opracowane przykłady na licencji [CC BY 4.0](LICENSE-CC-BY-4.0.txt). [Zakres licencji i zasady podania autorstwa](LICENSING.md)
