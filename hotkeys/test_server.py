import ctypes
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import server


class Optager:
    def __init__(self):
        self.log = []

    def __getattr__(self, navn):
        return lambda *a: self.log.append((navn, *a))


class PanelTest(unittest.TestCase):
    def setUp(self):
        mappe = tempfile.TemporaryDirectory()
        self.addCleanup(mappe.cleanup)
        self.fil = Path(mappe.name) / "knapper.json"
        self.gem([{"tekst": "Kopi", "taster": "ctrl+c"},
                  {"tekst": "K", "kæde": [{"åbn": "hemmelig.exe"}, {"vent": 1}, {"skriv": "æ😀"}]},
                  {"tekst": "L", "system": "lås"}])
        self.m = Optager()
        self.s = server.Server(("127.0.0.1", 0), "abcd2345", self.fil, self.m)
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.addCleanup(self.s.server_close)
        self.addCleanup(self.s.shutdown)

    def gem(self, knapper):
        self.fil.write_text(json.dumps({"sider": [{"navn": "A", "knapper": knapper}]}), "utf-8")

    def kald(self, sti, krop=None, kode="abcd2345"):
        r = urllib.request.Request(f"http://127.0.0.1:{self.s.server_port}{sti}",
                                   None if krop is None else json.dumps(krop).encode(),
                                   {"X-Kode": kode})
        try:
            with urllib.request.urlopen(r, timeout=5) as svar:
                return svar.status, svar.read().decode()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read().decode()

    def tryk(self, knap, side=0, **kw):
        version = json.loads(self.kald("/api/knapper")[1])["version"]
        return self.kald("/api/tryk", {"side": side, "knap": knap, "version": version}, **kw)[0]

    def test_handlinger(self):
        self.assertEqual([self.tryk(n) for n in range(3)], [200] * 3)
        self.assertEqual(self.m.log, [("taster", [0x11, 0x43]), ("aabn", "hemmelig.exe"),
                                      ("skriv", "æ😀"), ("laas",)])

    def test_forkert_kode_goer_intet(self):
        self.assertEqual(self.kald("/api/knapper", kode="x")[0], 401)
        self.assertEqual(self.tryk(0, kode=""), 401)
        self.assertEqual(self.m.log, [])

    def test_ugyldige_tryk_goer_intet(self):
        self.assertEqual([self.tryk(9), self.tryk(-1), self.tryk(True), self.tryk("0"), self.tryk(0, 5)],
                         [404, 400, 400, 400, 404])
        self.assertEqual(self.kald("/api/tryk", [1])[0], 400)
        self.assertEqual(self.m.log, [])

    def test_aendrede_knapper_afvises(self):
        self.assertEqual(self.kald("/api/tryk", {"side": 0, "knap": 0, "version": "gammel"})[0], 409)
        self.assertEqual(self.m.log, [])

    def test_kommandoer_sendes_ikke_til_telefonen(self):
        self.assertNotIn("hemmelig", self.kald("/api/knapper")[1])

    def test_filer_kan_ikke_hentes(self):
        for sti in ("/kode.txt", "/../kode.txt", "/server.py"):
            self.assertEqual(self.kald(sti)[0], 404)

    def test_fejl_i_knapper_forklares(self):
        self.gem([{"taster": "ctrl+hest"}])
        status, svar = self.kald("/api/knapper")
        self.assertEqual(status, 500)
        self.assertIn("ukendt tast 'hest'", svar)
        for daarlig in ({}, {"vent": -1}, {"system": "sluk"}, {"taster": "a", "skriv": "b"}, {"kæde": []}):
            with self.assertRaises(ValueError):
                server.tjek_handling(daarlig)

    def test_standardknapper_og_bom(self):
        self.fil.write_bytes(b"\xef\xbb\xbf" + server.STANDARD.read_bytes())
        self.assertEqual(len(server.laes_knapper(self.fil)[1]), 3)

    @unittest.skipUnless(ctypes.sizeof(ctypes.c_void_p) == 8, "64-bit")
    def test_input_har_windows_stoerrelse(self):
        self.assertEqual(ctypes.sizeof(server.INPUT), 40)

    def test_funktionstaster(self):
        self.assertEqual(server.tolk_taster("f1+f13+F24"), [0x70, 0x7C, 0x87])


if __name__ == "__main__":
    unittest.main()
