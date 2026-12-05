import datetime as dt
import json
import os
import tempfile
import unittest

from raccolta import search_console as sc


def finta_api(righe_per_dimensioni, siti=("https://arriva-to.it/",)):
    chiamate = []

    def http(url, metodo="GET", dati=None, intestazioni=None, **k):
        chiamate.append((url, metodo, dati))
        assert intestazioni["Authorization"] == "Bearer T"
        if url.endswith("/sites"):
            return {"siteEntry": [{"siteUrl": s, "permissionLevel": "siteRestrictedUser"} for s in siti]
                    + [{"siteUrl": "https://altro.it/", "permissionLevel": "siteUnverifiedUser"}]}
        return {"rows": righe_per_dimensioni[tuple(dati["dimensions"])]}

    return http, chiamate


RIGHE = {
    ("page",): [{"keys": ["https://arriva-to.it/come-arrivare/inalpi-arena.html"], "clicks": 3, "impressions": 120, "ctr": 0.025, "position": 7.43}],
    ("query", "page", "country", "device"): [{"keys": ["inalpi arena come arrivare", "https://arriva-to.it/come-arrivare/inalpi-arena.html", "ita", "MOBILE"], "clicks": 2, "impressions": 40, "ctr": 0.05, "position": 5.0}],
}


class SearchConsole(unittest.TestCase):
    def test_siti_solo_verificati(self):
        http, _ = finta_api(RIGHE, siti=("https://arriva-to.it/", "https://arrivato.flbanca.it/"))
        self.assertEqual(sc.siti("T", http), ["https://arriva-to.it/", "https://arrivato.flbanca.it/"])

    def test_interroga_url_e_righe(self):
        http, chiamate = finta_api(RIGHE)
        r = sc.interroga("https://arriva-to.it/", dt.date(2026, 12, 1), ["page"], "T", http)
        self.assertEqual(r, [{"page": "https://arriva-to.it/come-arrivare/inalpi-arena.html", "clic": 3, "impressioni": 120, "ctr": 0.025, "posizione": 7.43}])
        url, metodo, dati = chiamate[0]
        self.assertIn("/sites/https%3A%2F%2Farriva-to.it%2F/searchAnalytics/query", url)
        self.assertEqual((metodo, dati["startDate"], dati["endDate"]), ("POST", "2026-12-01", "2026-12-01"))

    def test_paginazione(self):
        piena = [{"keys": [f"p{i}"], "clicks": 0, "impressions": 1, "ctr": 0, "position": 1} for i in range(sc.LIMITE)]
        risposte = [{"rows": piena}, {"rows": piena[:3]}]

        def http(url, **k):
            return risposte.pop(0)

        self.assertEqual(len(sc.interroga("https://arriva-to.it/", dt.date(2026, 12, 1), ["page"], "T", http)), sc.LIMITE + 3)

    def test_raccogli_scrive_un_file_per_giorno(self):
        http, _ = finta_api(RIGHE)
        with tempfile.TemporaryDirectory() as d:
            scritti = sc.raccogli([dt.date(2026, 12, 1), dt.date(2026, 12, 2)], "T", d, http)
            self.assertEqual(scritti, ["2026-12-01", "2026-12-02"])
            with open(os.path.join(d, "2026-12-01.json")) as f:
                dati = json.load(f)
            sito = dati["siti"]["https://arriva-to.it/"]
            self.assertEqual(sito["pagine"][0]["impressioni"], 120)
            self.assertEqual(sito["dettaglio"][0]["query"], "inalpi arena come arrivare")
            self.assertEqual(sc.raccogli([dt.date(2026, 12, 1)], "T", d, http), [])

    def test_nessuna_proprieta_e_un_errore(self):
        http, _ = finta_api(RIGHE, siti=())
        with tempfile.TemporaryDirectory() as d, self.assertRaises(sc.ErroreFonte):
            sc.raccogli([dt.date(2026, 12, 1)], "T", d, http)

    def test_un_giorno_in_errore_non_ferma_gli_altri(self):
        base, _ = finta_api(RIGHE)

        def http(url, metodo="GET", dati=None, **k):
            if dati and dati["startDate"] == "2026-12-01":
                raise sc.ErroreFonte("HTTP 500")
            return base(url, metodo=metodo, dati=dati, **k)

        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(sc.ErroreFonte) as e:
                sc.raccogli([dt.date(2026, 12, 1), dt.date(2026, 12, 2)], "T", d, http)
            self.assertIn("2026-12-01", str(e.exception))
            self.assertTrue(os.path.exists(os.path.join(d, "2026-12-02.json")))
            self.assertFalse(os.path.exists(os.path.join(d, "2026-12-01.json")))
