#!/usr/bin/env python3
"""Passive ATMOSNET serial recorder. No serial write calls."""
import argparse
import datetime as dt
import json
from pathlib import Path
import queue
import sys
import socket
from urllib.parse import urlsplit
import threading
import time


def utc(ns):
    s, n = divmod(ns, 1_000_000_000)
    return dt.datetime.fromtimestamp(s, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S') + f'.{n:09d}Z'


class Capture:
    def __init__(self, folder, port):
        self.folder = folder
        self.lock = threading.Lock()
        self.start = time.monotonic_ns()
        self.offset = 0
        self.closed = False
        self.raw = (folder / 'rs485.bin').open('xb')
        self.log = (folder / 'events.jsonl').open('x', encoding='utf-8', newline='\n')
        self.event('start', port=port, baud=57600, data_bits=8, parity='E', stop_bits=1,
                   transport='raw_tcp' if port.startswith('socket://') else 'serial',
                   timing='host receive chunk completion; not wire timestamps')

    def _event(self, kind, **fields):
        row = dict(type=kind, utc=utc(time.time_ns()), elapsed_ns=time.monotonic_ns()-self.start,
                   offset=self.offset, **fields)
        self.log.write(json.dumps(row, ensure_ascii=False)+'\n')
        self.log.flush()

    def event(self, kind, **fields):
        with self.lock:
            if not self.closed:
                self._event(kind, **fields)

    def receive(self, data):
        with self.lock:
            if self.closed:
                return
            self.raw.write(data)
            self.raw.flush()
            self._event('rx', length=len(data), hex=data.hex(' ').upper())
            self.offset += len(data)

    def close(self, reason):
        with self.lock:
            if not self.closed:
                try:
                    self._event('stop', reason=reason, total_bytes=self.offset)
                finally:
                    self.closed = True
                    self.raw.close()
                    self.log.close()


OPERATIONS = {
    1: ('Normalna komunikacja przed testami', 300, False),
    2: ('Otwarcie aplikacji WG1000', 10, False),
    3: ('Podgląd temperatur', 10, False),
    4: ('CO1: otwarcie ustawień', 10, False),
    5: ('CO1: zmiana temperatury (dzienna) przez WG1000', 15, True),
    6: ('CO1: zmiana temperatury (nocna) przez WG1000', 15, True),
    7: ('CO1: otwarcie harmonogramu', 10, False),
    8: ('CO1: zmiana jednego przedziału w nieaktywnym harmonogramie przez WG1000', 30, True),
    9: ('CO1: przełączenie programu czasowego przez WG1000 (jeśli bezpieczne)', 15, True),
    10: ('CO1: zmiana trybu pracy przez WG1000 (jeśli bezpieczne)', 15, True),
    11: ('CO2: otwarcie ustawień', 10, False),
    12: ('CO2: zmiana temperatury (dzienna) przez WG1000', 15, True),
    13: ('CO2: zmiana temperatury (nocna) przez WG1000', 15, True),
    14: ('CO2: otwarcie harmonogramu', 10, False),
    15: ('CO2: zmiana jednego przedziału w nieaktywnym harmonogramie przez WG1000', 30, True),
    16: ('CO2: przełączenie programu czasowego przez WG1000 (jeśli bezpieczne)', 15, True),
    17: ('CO2: zmiana trybu pracy przez WG1000 (jeśli bezpieczne)', 15, True),
    18: ('CWU: otwarcie ustawień', 10, False),
    19: ('CWU: zmiana temperatury (komfortowa) przez WG1000', 15, True),
    20: ('CWU: zmiana temperatury (obniżona) przez WG1000', 15, True),
    21: ('CWU: otwarcie harmonogramu', 10, False),
    22: ('CWU: zmiana jednego przedziału w nieaktywnym harmonogramie przez WG1000', 30, True),
    23: ('CWU: przełączenie programu czasowego przez WG1000 (jeśli bezpieczne)', 15, True),
    24: ('CWU: zmiana trybu pracy przez WG1000 (jeśli bezpieczne)', 15, True),
    25: ('Korekta temperatury pokojowej przez WG1000 (jeśli dostępna i bezpieczna)', 15, True),
    26: ('Odczyt: Ustawienia ogólne regulatora', 10, False),
    27: ('Odczyt: Parametry obiegów grzewczych', 10, False),
    28: ('Odczyt: Konfiguracja hydrauliczna', 10, False),
    29: ('Odczyt: Ustawienia źródeł ciepła', 10, False),
    30: ('Odczyt: Ustawienia systemowe', 10, False),
    31: ('Odczyt: Lista czujników', 10, False),
    32: ('Odczyt: Informacje systemowe ACD04', 10, False),
    33: ('Odczyt: Informacje o WG1000', 10, False),
    34: ('Odczyt: Diagnostyka sieci', 10, False),
    35: ('Odczyt: Alarmy i błędy', 10, False),
    36: ('Odczyt: Lista urządzeń ARU', 10, False),
    37: ('Odczyt: Szczegóły ARU30', 10, False),
    38: ('Odczyt: Szczegóły ARU10', 10, False),
    39: ('Zamknięcie i ponowne otwarcie aplikacji', 10, False),
    40: ('ARU30: zmiana temperatury (jeśli pod ręką)', 15, True),
    41: ('ARU30: zmiana trybu (jeśli pod ręką i bezpieczna)', 15, True),
    42: ('ARU10: obserwacja normalnej komunikacji', 60, False),
    43: ('Restart WG1000 (wyłącznie zdalnie, jeśli bezpieczny)', 180, False),
    44: ('Normalna komunikacja po testach', 300, False),
    45: ('Długotrwały nasłuch (kilka godzin lub noc)', 0, False),
}

def menu(operations):
    for nr, (name, seconds, change) in operations.items():
        print(f"{nr:2d}. {name} | {seconds} s" if seconds else f"{nr:2d}. {name}")
    print("Enter lub numer bieżącej czynności: następny etap. /skip = pomiń; /add OPIS = dodaj; /menu = lista; /stop = koniec.", flush=True)


def read_operation_line():
    if sys.stdin.isatty() and sys.stdout.isatty():
        return input()
    raw = getattr(getattr(sys.stdin, 'buffer', None), 'raw', None)
    if raw is None:
        return input()
    # Avoid holding a buffered stdin lock if the main thread exits on disconnect.
    line = raw.readline()
    if not line:
        raise EOFError
    return line.decode(sys.stdin.encoding or 'utf-8', errors=sys.stdin.errors or 'strict')


def keyboard(cap, stop):
    operations = OPERATIONS.copy()
    nr, stage = 1, 0
    menu(operations)
    def prompt():
        if nr not in operations:
            print('Lista zakończona. Nasłuch trwa. /add OPIS lub /stop.', flush=True)
            return
        name, seconds, change = operations[nr]
        phases = ['PRZED ZMIANĄ: oznacz, następnie zmień parametr', 'PRZED PRZYWRÓCENIEM: oznacz po obserwacji, następnie przywróć wartość', 'KONIEC: potwierdź przywrócenie po obserwacji'] if change else ['START', 'KONIEC']
        print(f'[{nr}] {name} | {phases[stage]} | obserwacja: {seconds} s (orientacyjnie)' if seconds else f'[{nr}] {name} | {phases[stage]}', flush=True)
    prompt()
    while not stop.is_set():
        try:
            line = read_operation_line().strip()
        except (EOFError, OSError):
            return
        if line == '/stop':
            if stage and nr in operations:
                cap.event('operation_incomplete', operation_id=nr, operation=operations[nr][0], stage=stage)
                if operations[nr][2]: print('Sprawdź, czy przywrócono pierwotną nastawę.', flush=True)
            stop.set(); return
        if line in ('/menu', '/help'):
            menu(operations); prompt(); continue
        if line.startswith('/add '):
            name = line[5:].strip()
            if not name: continue
            k = max(operations)+1
            operations[k] = (name, 15, False)
            cap.event('operation_added', operation_id=k, operation=name)
            print(f'Dodano {k}: {name} na końcu listy.', flush=True); prompt(); continue
        if line == '/skip' or line.startswith('/skip '):
            if nr not in operations: continue
            if stage and operations[nr][2]:
                print('Rozpoczęto zmianę. Przywróć nastawę i zakończ czynność; pominięcie zablokowane.', flush=True); continue
            cap.event('marker', operation_id=nr, operation=operations[nr][0], phase='POMINIĘTO', text=line[5:].strip())
            nr += 1; stage = 0; prompt(); continue
        parts = line.split(maxsplit=1)
        if not line or (parts and parts[0].isdigit()):
            if nr not in operations: continue
            if line and int(parts[0]) != nr:
                print(f'Bieżąca czynność: {nr}. Użyj /skip, jeśli niedostępna.', flush=True); continue
            name, seconds, change = operations[nr]
            phases = ['PRZED_ZMIANA','PRZED_PRZYWROCENIEM','KONIEC'] if change else ['START','KONIEC']
            cap.event('marker', operation_id=nr, operation=name, phase=phases[stage], text=parts[1] if len(parts)>1 else '')
            stage += 1
            if stage == len(phases): nr += 1; stage = 0
            prompt()
        else:
            cap.event('marker', text=line)
            print('Zapisano notatkę.', flush=True)

def main():
    p = argparse.ArgumentParser(description='ATMOSNET: pasywny zapis RS485 57600 8E1')
    p.add_argument('--port', help='np. COM3, /dev/ttyUSB0 lub socket://IP:PORT')
    p.add_argument('--list', action='store_true', help='lista portów')
    p.add_argument('--out', default='nagrania', help='katalog sesji')
    args = p.parse_args()
    tcp = bool(args.port and args.port.startswith('socket://'))
    serial = None
    if args.list or not tcp:
        try:
            import serial
            from serial.tools import list_ports
        except ImportError:
            p.exit(2, 'Zainstaluj pyserial: python -m pip install pyserial\n')
    if args.list:
        for port in list_ports.comports():
            print(port.device, port.description)
        return 0
    if not args.port:
        p.error('Podaj --port albo --list')
    errors = (OSError,) if tcp else (OSError, serial.SerialException)
    ser = None
    try:
        if tcp:
            url = urlsplit(args.port)
            if not url.hostname or not url.port or url.path or url.query or url.fragment or url.username:
                raise ValueError('Użyj socket://IP:PORT')
            ser = socket.create_connection((url.hostname, url.port), timeout=5)
            ser.settimeout(0.1)
            print('TCP RAW: ustaw 57600 8E1 na konwerterze; skrypt nie konfiguruje RS485.', flush=True)
        else:
            ser = serial.Serial(port=None, baudrate=57600, bytesize=serial.EIGHTBITS,
                                parity=serial.PARITY_EVEN, stopbits=serial.STOPBITS_ONE,
                                timeout=0.1, xonxoff=False, rtscts=False, dsrdtr=False)
            ser.dtr = False
            ser.rts = False
            ser.port = args.port
            ser.open()
    except errors + (ValueError,) as e:
        if ser is not None:
            ser.close()
        p.exit(1, f'Nie można otworzyć portu: {e}\n')
    cap = None
    stop = threading.Event()
    reason = 'user'
    try:
        folder = Path(args.out) / dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
        folder.mkdir(parents=True, exist_ok=False)
        cap = Capture(folder, args.port)
        print(f'Zapis: {folder.resolve()}\nEnter lub numer bieżącej czynności przechodzi do następnego etapu. /stop kończy nagranie.\nNie wysyłamy danych do portu.', flush=True)
        threading.Thread(target=keyboard, args=(cap, stop), daemon=True).start()
        next_status = time.monotonic()+10
        while not stop.is_set():
            # Read available bytes, or wait for one; preserve the received byte stream.
            if tcp:
                try:
                    data = ser.recv(65536)
                except socket.timeout:
                    data = None
                if data == b'':
                    raise ConnectionError('Konwerter zamknął połączenie TCP; nagranie przerwane')
            else:
                data = ser.read(min(65536, max(1, ser.in_waiting)))
            if data:
                cap.receive(data)
            if time.monotonic() >= next_status:
                print(f'[RX] {cap.offset} B', flush=True)
                next_status = time.monotonic()+10
    except KeyboardInterrupt:
        reason = 'ctrl_c'
    except errors as e:
        reason = 'error: '+str(e)
        if cap:
            cap.event('error', message=str(e))
        print(reason, file=sys.stderr)
        return 1
    finally:
        stop.set()
        try:
            if cap:
                cap.close(reason)
                print(f'Zakończono: {cap.offset} B', flush=True)
        finally:
            ser.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
