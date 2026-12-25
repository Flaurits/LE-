"""Hotkey-panel: tryk på telefonen, og pc'en trykker på tasterne.

Kører på Windows-pc'en og bruger kun Pythons standardbibliotek.
Telefonen sender kun nummeret på en knap. Hvad knappen gør, står i
knapper.json på pc'en, så telefonen aldrig selv kan vælge en kommando.
"""
import argparse
import ctypes
import hashlib
import hmac
import json
import os
import secrets
import shutil
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MAPPE = Path(__file__).resolve().parent
KNAPPER = MAPPE / "knapper.json"
STANDARD = MAPPE / "knapper.standard.json"
KODEFIL = MAPPE / "kode.txt"
SIDE = MAPPE / "panel.html"
MAKS_VENT = 10_000

# --- Taster -----------------------------------------------------------------

VK = {
    "ctrl": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B, "altgr": 0xA5,
    "enter": 0x0D, "esc": 0x1B, "tab": 0x09, "mellemrum": 0x20, "space": 0x20,
    "backspace": 0x08, "delete": 0x2E, "insert": 0x2D,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
    "op": 0x26, "ned": 0x28, "venstre": 0x25, "højre": 0x27,
    "printscreen": 0x2C, "plus": 0xBB, "komma": 0xBC, "minus": 0xBD, "punktum": 0xBE,
    "lydfra": 0xAD, "lydned": 0xAE, "lydop": 0xAF,
    "næste": 0xB0, "forrige": 0xB1, "stop": 0xB2, "afspil": 0xB3,
}
VK.update({c: ord(c.upper()) for c in "abcdefghijklmnopqrstuvwxyz0123456789"})
VK.update({f"f{n}": 0x6F + n for n in range(1, 25)})

# Taster, som Windows kun genkender rigtigt med "extended"-flaget.
UDVIDET = {0x5B, 0xA5, 0x2E, 0x2D, 0x24, 0x23, 0x21, 0x22, 0x26, 0x28, 0x25, 0x27,
           0x2C, 0xAD, 0xAE, 0xAF, 0xB0, 0xB1, 0xB2, 0xB3}

TAST_UDVIDET, TAST_OP, TAST_UNICODE = 0x1, 0x2, 0x4


def tolk_taster(tekst):
    """'ctrl+shift+s' -> liste af tastekoder."""
    koder = []
    for navn in tekst.lower().split("+"):
        navn = navn.strip()
        if navn not in VK:
            raise ValueError(f"ukendt tast '{navn}' i '{tekst}'")
        koder.append(VK[navn])
    return koder


# Faste bredder, så strukturerne passer til Windows' INPUT.
class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", ctypes.c_uint16), ("wScan", ctypes.c_uint16),
                ("dwFlags", ctypes.c_uint32), ("time", ctypes.c_uint32),
                ("dwExtraInfo", ctypes.c_size_t)]


class MOUSEINPUT(ctypes.Structure):  # Største medlem; giver unionen rigtig størrelse.
    _fields_ = [("dx", ctypes.c_int32), ("dy", ctypes.c_int32),
                ("mouseData", ctypes.c_uint32), ("dwFlags", ctypes.c_uint32),
                ("time", ctypes.c_uint32), ("dwExtraInfo", ctypes.c_size_t)]


class INPUTUNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.c_uint32), ("u", INPUTUNION)]


class Windows:
    """Udfører handlingerne på en rigtig Windows-pc."""

    def __init__(self):
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.user32.SendInput.argtypes = [ctypes.c_uint32, ctypes.POINTER(INPUT), ctypes.c_int]
        self.user32.SendInput.restype = ctypes.c_uint32

    def _send(self, haendelser):
        felt = (INPUT * len(haendelser))()
        for plads, (vk, scan, flag) in zip(felt, haendelser):
            plads.type = 1  # INPUT_KEYBOARD
            plads.u.ki = KEYBDINPUT(vk, scan, flag, 0, 0)
        if self.user32.SendInput(len(felt), felt, ctypes.sizeof(INPUT)) != len(felt):
            raise OSError("Windows afviste tastetrykket (kører programmet som administrator?)")

    def _tast(self, vk, op):
        flag = (TAST_UDVIDET if vk in UDVIDET else 0) | (TAST_OP if op else 0)
        return vk, self.user32.MapVirtualKeyW(vk, 0) & 0xFF, flag

    def taster(self, koder):
        try:
            self._send([self._tast(vk, False) for vk in koder])
            time.sleep(0.03)
        finally:  # Slip altid tasterne igen, så Ctrl ikke hænger.
            self._send([self._tast(vk, True) for vk in reversed(koder)])

    def skriv(self, tekst):
        for tegn in tekst.replace("\r\n", "\n"):
            if tegn == "\n":
                self.taster([VK["enter"]])
                continue
            raa = tegn.encode("utf-16-le")
            for i in range(0, len(raa), 2):
                enhed = int.from_bytes(raa[i:i + 2], "little")
                self._send([(0, enhed, TAST_UNICODE), (0, enhed, TAST_UNICODE | TAST_OP)])

    def aabn(self, maal):
        os.startfile(maal)

    def laas(self):
        if not self.user32.LockWorkStation():
            raise OSError("Kunne ikke låse pc'en")


class Test:
    """Skriver handlingerne i stedet for at udføre dem."""

    def taster(self, koder):
        print("  TEST taster:", [hex(k) for k in koder], flush=True)

    def skriv(self, tekst):
        print("  TEST skriv:", tekst, flush=True)

    def aabn(self, maal):
        print("  TEST åbn:", maal, flush=True)

    def laas(self):
        print("  TEST lås pc", flush=True)


# --- Knapper ----------------------------------------------------------------

HANDLINGER = ("taster", "skriv", "åbn", "system", "vent", "kæde")


def tjek_handling(h, i_kaede=False):
    if not isinstance(h, dict):
        raise ValueError("en handling skal stå i { }")
    fundet = [n for n in HANDLINGER if n in h]
    if len(fundet) != 1:
        raise ValueError(f"skal have præcis én af: {', '.join(HANDLINGER)}")
    navn, vaerdi = fundet[0], h[fundet[0]]
    if navn == "kæde":
        if i_kaede or not isinstance(vaerdi, list) or not vaerdi:
            raise ValueError("'kæde' skal være en liste og må ikke stå inde i en anden kæde")
        for trin in vaerdi:
            tjek_handling(trin, True)
    elif navn == "vent":
        if type(vaerdi) is not int or not 0 <= vaerdi <= MAKS_VENT:
            raise ValueError(f"'vent' skal være 0-{MAKS_VENT} millisekunder")
    elif not isinstance(vaerdi, str) or not vaerdi:
        raise ValueError(f"'{navn}' skal være tekst")
    elif navn == "taster":
        tolk_taster(vaerdi)
    elif navn == "system" and vaerdi != "lås":
        raise ValueError("'system' kan kun være 'lås'")


def laes_knapper(sti):
    """Returnerer (version, sider). Kaster ValueError med en læsbar besked."""
    raa = sti.read_bytes()
    try:
        data = json.loads(raa.decode("utf-8-sig"))
    except UnicodeDecodeError:
        raise ValueError(f"{sti.name} skal gemmes som UTF-8") from None
    except json.JSONDecodeError as e:
        raise ValueError(f"{sti.name}, linje {e.lineno}: fejl i JSON ({e.msg}). "
                         "Mangler der et komma, eller er der ét for meget?") from None
    sider = data.get("sider") if isinstance(data, dict) else None
    if not isinstance(sider, list) or not sider:
        raise ValueError(f"{sti.name} mangler listen 'sider'")
    for side in sider:
        if not isinstance(side, dict) or not isinstance(side.get("knapper"), list):
            raise ValueError("hver side skal have en liste med 'knapper'")
        for nr, knap in enumerate(side["knapper"], 1):
            try:
                tjek_handling(knap)
            except ValueError as e:
                raise ValueError(f"side '{side.get('navn', '?')}', knap {nr}: {e}") from None
    return hashlib.sha256(raa).hexdigest()[:12], sider


def udfoer(handling, maskine):
    if "kæde" in handling:
        for trin in handling["kæde"]:
            udfoer(trin, maskine)
    elif "vent" in handling:
        time.sleep(handling["vent"] / 1000)
    elif "taster" in handling:
        maskine.taster(tolk_taster(handling["taster"]))
    elif "skriv" in handling:
        maskine.skriv(handling["skriv"])
    elif "åbn" in handling:
        maskine.aabn(handling["åbn"])
    else:
        maskine.laas()


# --- Webserver --------------------------------------------------------------

class Panel(BaseHTTPRequestHandler):
    timeout = 15
    server_version = "HotkeyPanel"

    def _svar(self, status, krop, slags="application/json; charset=utf-8"):
        if not isinstance(krop, bytes):
            krop = json.dumps(krop, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", slags)
        self.send_header("Content-Length", str(len(krop)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(krop)

    def _godkendt(self):
        # Egen header: fremmede hjemmesider kan ikke sende den hertil uden CORS-tilladelse.
        kode = self.headers.get("X-Kode", "").strip().lower()
        if hmac.compare_digest(kode.encode(), self.server.kode.encode()):
            return True
        self._svar(401, {"fejl": "Forkert kode"})
        return False

    def do_GET(self):
        if self.path.split("?")[0] == "/":
            return self._svar(200, SIDE.read_bytes(), "text/html; charset=utf-8")
        if self.path != "/api/knapper":
            return self._svar(404, {"fejl": "Findes ikke"})
        if not self._godkendt():
            return None
        try:
            version, sider = laes_knapper(self.server.knapper)
        except (OSError, ValueError) as e:
            return self._svar(500, {"fejl": str(e)})
        vis = [{"navn": s.get("navn", ""), "knapper": [
            {n: k.get(n, "") for n in ("tekst", "ikon", "farve")} for k in s["knapper"]]}
            for s in sider]
        return self._svar(200, {"version": version, "sider": vis})

    def do_POST(self):
        try:
            laengde = int(self.headers.get("Content-Length", ""))
        except ValueError:
            laengde = -1
        if not 0 <= laengde <= 1000:
            self.close_connection = True
            return self._svar(400, {"fejl": "Ugyldig forespørgsel"})
        krop = self.rfile.read(laengde)
        if self.path != "/api/tryk":
            return self._svar(404, {"fejl": "Findes ikke"})
        if not self._godkendt():
            return None
        try:
            data = json.loads(krop)
            s, k = data["side"], data["knap"]
            if type(s) is not int or type(k) is not int or s < 0 or k < 0:
                raise ValueError
        except (ValueError, KeyError, TypeError):
            return self._svar(400, {"fejl": "Ugyldig forespørgsel"})
        try:
            version, sider = laes_knapper(self.server.knapper)
            if data.get("version") != version:
                return self._svar(409, {"fejl": "Knapperne er ændret"})
            if s >= len(sider) or k >= len(sider[s]["knapper"]):
                return self._svar(404, {"fejl": "Knappen findes ikke"})
            knap = sider[s]["knapper"][k]
            print(time.strftime("%H:%M:%S"), knap.get("tekst", "(uden navn)"), flush=True)
            with self.server.laas:  # Én handling ad gangen.
                udfoer(knap, self.server.maskine)
        except (OSError, ValueError) as e:
            print("  FEJL:", e, flush=True)
            return self._svar(500, {"fejl": str(e)})
        return self._svar(200, {"ok": True})

    def log_message(self, *_):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # På Windows ville genbrug lade to servere dele porten i stilhed.
    allow_reuse_address = os.name != "nt"

    def __init__(self, adresse, kode, knapper, maskine):
        self.kode, self.knapper, self.maskine = kode, knapper, maskine
        self.laas = threading.Lock()
        super().__init__(adresse, Panel)


def hent_kode():
    if KODEFIL.exists():
        kode = KODEFIL.read_text(encoding="utf-8-sig").strip().lower()
        if len(kode) >= 8:
            return kode
    kode = "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(8))
    KODEFIL.write_text(kode + "\n", encoding="utf-8")
    return kode


def lokal_ip():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))  # Sender intet; finder kun netkortet.
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    p = argparse.ArgumentParser(description="Hotkey-panel til telefon eller tablet")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--test", action="store_true", help="vis handlingerne uden at udføre dem")
    a = p.parse_args()
    if os.name != "nt" and not a.test:
        sys.exit("Programmet skal køre på Windows-pc'en. Brug --test for at prøve det her.")
    if not KNAPPER.exists():
        shutil.copyfile(STANDARD, KNAPPER)
    try:
        laes_knapper(KNAPPER)
    except ValueError as e:
        print("ADVARSEL:", e)
    kode = hent_kode()
    try:
        server = Server(("0.0.0.0", a.port), kode, KNAPPER, Test() if a.test else Windows())
    except OSError as e:
        sys.exit(f"Kunne ikke bruge port {a.port}: {e}\nKører panelet allerede? Prøv ellers --port 8766")
    print(f"\n  Åbn på telefonen:  http://{lokal_ip()}:{a.port}\n  Kode:              {kode}\n"
          f"\n  Ret knapper i:     {KNAPPER}\n  Stop med Ctrl+C\n", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stoppet.")


if __name__ == "__main__":
    main()
