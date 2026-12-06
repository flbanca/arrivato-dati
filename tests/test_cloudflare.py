import datetime as dt
import json
import os
import tempfile
import unittest

from raccolta import cloudflare as cf


def finta(errori=None):
    visto = []

    def http(url, metodo="GET", dati=None, intestazioni=None, **k):
        visto.append((url, dati))
        assert intestazioni["Authorization"] == "Bearer T"
        if url.endswith("/rum/site_info/list"):
            return {"result": [{"host": "altro.it", "site_tag": "x"}, {"host": "arriva-to.it", "site_tag": "TAG"}]}
        if errori:
            return {"data": None, "errors": [{"message": errori}]}
        return {"data": {"viewer": {"accounts": [{"rumPageloadEventsAdaptiveGroups": [
            {"count": 12, "sum": {"visits": 9}, "dimensions": {"requestPath": "/come-arrivare/", "refererHost": "l.instagram.com", "deviceType": "mobile", "countryName": "IT"}},
            {"count": 3, "sum": {"visits": 3}, "dimensions": {"requestPath": "/", "refererHost": "", "deviceType": "desktop", "countryName": "IT"}},
        ]}]}}}

    return http, visto


class Cloudflare(unittest.TestCase):
    def test_site_tag(self):
        http, _ = finta()
        self.assertEqual(cf.site_tag("ACC", "T", http), "TAG")

    def test_visite_e_variabili(self):
        http, visto = finta()
        righe = cf.visite("ACC", "TAG", dt.date(2026, 12, 4), "T", http)
        self.assertEqual(righe[0], {"percorso": "/come-arrivare/", "provenienza": "l.instagram.com", "dispositivo": "mobile", "paese": "IT", "pagine_viste": 12, "visite": 9})
        variabili = visto[-1][1]["variables"]
        self.assertEqual(variabili["account"], "ACC")
        self.assertEqual(variabili["filtro"], {"siteTag": "TAG", "datetime_geq": "2026-12-03T23:00:00Z", "datetime_lt": "2026-12-04T23:00:00Z"})

    def test_limiti_del_giorno_di_torino(self):
        self.assertEqual(cf.limiti(dt.date(2026, 12, 5)), ("2026-12-04T23:00:00Z", "2026-12-05T23:00:00Z"))  # ora solare
        self.assertEqual(cf.limiti(dt.date(2026, 7, 1)), ("2026-06-30T22:00:00Z", "2026-07-01T22:00:00Z"))  # ora legale
        self.assertEqual(cf.limiti(dt.date(2026, 3, 29)), ("2026-03-28T23:00:00Z", "2026-03-29T22:00:00Z"))  # giorno di 23 ore

    def test_errore_graphql(self):
        http, _ = finta(errori="unknown field")
        with self.assertRaises(cf.ErroreFonte):
            cf.visite("ACC", "TAG", dt.date(2026, 12, 4), "T", http)

    def test_raccogli(self):
        http, _ = finta()
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(cf.raccogli([dt.date(2026, 12, 4)], "ACC", "T", d, http), ["2026-12-04"])
            with open(os.path.join(d, "2026-12-04.json")) as f:
                self.assertEqual(len(json.load(f)["righe"]), 2)

    def test_una_risposta_piu_povera_non_sostituisce_il_giorno_salvato(self):
        http, _ = finta()
        riga = lambda p: {"percorso": p, "provenienza": "", "dispositivo": "mobile", "paese": "IT", "pagine_viste": 1, "visite": 1}
        with tempfile.TemporaryDirectory() as d:
            intero = {"data": "2026-12-04", "righe": [riga("/"), riga("/a"), riga("/b")]}
            with open(os.path.join(d, "2026-12-04.json"), "w") as f:
                json.dump(intero, f)
            # Cloudflare ora dà 2 righe (un campione): il giorno con 3 righe resta com'è.
            self.assertEqual(cf.raccogli([dt.date(2026, 12, 4)], "ACC", "T", d, http), [])
            with open(os.path.join(d, "2026-12-04.json")) as f:
                self.assertEqual(json.load(f), intero)
            # Con una riga sola salvata, le 2 nuove sono un dato migliore: si scrive.
            with open(os.path.join(d, "2026-12-05.json"), "w") as f:
                json.dump({"data": "2026-12-05", "righe": [riga("/")]}, f)
            self.assertEqual(cf.raccogli([dt.date(2026, 12, 5)], "ACC", "T", d, http), ["2026-12-05"])

    def test_oltre_il_limite_divide_la_finestra(self):
        richieste = []

        def riga(p):
            return {"count": 1, "sum": {"visits": 1}, "dimensions": {"requestPath": p, "refererHost": "", "deviceType": "mobile", "countryName": "IT"}}

        def http(url, metodo="GET", dati=None, intestazioni=None, **k):
            f = dati["variables"]["filtro"]
            richieste.append((f["datetime_geq"], f["datetime_lt"]))
            if len(richieste) == 1:  # giorno intero: pieno, va diviso
                return {"data": {"viewer": {"accounts": [{"rumPageloadEventsAdaptiveGroups": [riga("/x")] * cf.LIMITE}]}}}
            return {"data": {"viewer": {"accounts": [{"rumPageloadEventsAdaptiveGroups": [riga("/a"), riga("/b")]}]}}}

        righe = cf.visite("ACC", "TAG", dt.date(2026, 12, 4), "T", http)
        self.assertEqual(richieste, [("2026-12-03T23:00:00Z", "2026-12-04T23:00:00Z"),
                                     ("2026-12-03T23:00:00Z", "2026-12-04T11:00:00Z"),
                                     ("2026-12-04T11:00:00Z", "2026-12-04T23:00:00Z")])
        # Le stesse dimensioni nelle due metà si sommano.
        self.assertEqual(sorted((r["percorso"], r["visite"]) for r in righe), [("/a", 2), ("/b", 2)])
