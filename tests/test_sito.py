import datetime as dt
import json
import os
import tempfile
import unittest

from analisi import sito

D = dt.date


class Sito(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        righe = [
            {"percorso": "/", "provenienza": "l.instagram.com", "dispositivo": "mobile", "paese": "IT", "visite": 3, "pagine_viste": 4},
            {"percorso": "/come-arrivare/inalpi-arena.html", "provenienza": "", "dispositivo": "mobile", "paese": "IT", "visite": 2, "pagine_viste": 2},
            {"percorso": "/", "provenienza": "", "dispositivo": "desktop", "paese": "US", "visite": 1, "pagine_viste": 1},
        ]
        with open(os.path.join(self.dir, "2026-12-04.json"), "w") as f:
            json.dump({"data": "2026-12-04", "righe": righe}, f)

    def test_totali(self):
        self.assertEqual(sito.totali(self.dir, [D(2026, 12, 4), D(2026, 12, 5)]),
                         {"giorni": 1, "visite": 6, "pagine_viste": 7})

    def test_per_percorso(self):
        p = sito.per_percorso(self.dir, [D(2026, 12, 4)])
        self.assertEqual(p["/"], {"visite": 4, "pagine_viste": 5})

    def test_per_provenienza_diretto(self):
        p = sito.per_provenienza(self.dir, [D(2026, 12, 4)])
        self.assertEqual(p, {"l.instagram.com": 3, "(diretto)": 3})
