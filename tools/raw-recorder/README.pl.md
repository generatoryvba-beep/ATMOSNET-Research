# ATMOSNET RAW Recorder v1.7

[English version](README.md)

Pasywny rejestrator strumienia bajtów ATMOSNET RS485 uruchamiany z terminala. Wymaga Pythona 3.9 lub nowszego.

## Podłączenie

- **RAW TCP.** Ustaw konwerter w przezroczystym trybie serwera TCP z parametrami **57600 bit/s, 8E1**. Wyłącz nagłówki dodawane przez konwerter i komunikaty podtrzymujące. Uruchom `python atmos_recorder.py --port socket://ADRES_KONWERTERA:PORT` z adresem i portem konwertera. Program nawiązuje połączenie TCP i odbiera dane aplikacyjne. Konfigurację wykonuje się w konwerterze. Sprawdź, czy kolejny klient nie rozłączy istniejącego połączenia.
- **USB–RS485.** Zainstaluj pySerial poleceniem `python -m pip install pyserial`. Pokaż listę portów przez `python atmos_recorder.py --list`, a następnie uruchom `python atmos_recorder.py --port COM3` w Windows lub podaj `/dev/ttyUSB0` w Linuksie. Użyj izolowanego odbiornika lub adaptera ze sprzętowo wyłączonym nadajnikiem. Przy wyłączonym zasilaniu dołącz krótkie odgałęzienie A/B bez dodatkowej terminacji i polaryzacji. Połączenie odniesienia wykonaj zgodnie z dokumentacją adaptera. Zacisk zasilania pozostaw odłączony. Program ustawia **57600 bit/s, 8E1** i wyłącza kontrolę przepływu, RTS oraz DTR.

## Nagrywanie

Enter lub numer bieżącej czynności zapisuje następny etap. **45 fabrycznych czynności** zachowuje kolejność z wersji 1.7. Polecenie `/menu` pokazuje listę, `/skip POWÓD` pomija krok, `/add OPIS` dopisuje czynność na końcu listy bieżącej sesji, a `/stop` kończy zapis. Pozostały tekst staje się notatką. Czasy są orientacyjne. Dla zmiany nastawy postaw znaczniki przed zmianą, przed przywróceniem pierwotnej wartości i po potwierdzeniu przywrócenia. Operator wykonuje te czynności w istniejącym interfejsie WG1000 lub ARU. Rejestrator zapisuje wyłącznie ich znaczniki. Pomiń czynności, których nie można wykonać bezpiecznie.

Każda sesja zapisuje `rs485.bin` z niezmienionymi bajtami i `events.jsonl` z porcjami HEX, offsetami, czasem UTC, monotonicznym czasem od startu w nanosekundach i znacznikami. Domyślny katalog to `nagrania/`, można zmienić go opcją `--out`. Czas dotyczy odebrania porcji na komputerze. Buforowanie USB i TCP wpływa na różnicę względem czasu transmisji. Program nie rozpoznaje kierunku nadawania, nie sprawdza CRC i nie rejestruje WebSocket. Po utracie TCP rozpocznij nową sesję. Przejrzyj dane instalacji i notatki przed udostępnieniem nagrań.

Testy offline uruchom w tym katalogu poleceniem `python -m unittest -v`. Używają lokalnego połączenia TCP i symulowanego adaptera USB.
