import datetime as dt
import json
import os
import tempfile
import unittest

from analisi import cruscotto
from raccolta.comune import scrivi_json


class Cruscotto(unittest.TestCase):
    def setUp(self):
        self.r = tempfile.mkdtemp()
        d = f"{self.r}/dati"
        os.makedirs(d)
        with open(f"{d}/conteggi.csv", "w") as f:
            f.write("data,google_impressioni,google_clic,ig_copertura,ig_visite_profilo,ig_tocchi_link,ig_follower,sito_visite,sito_pagine_viste\n"
                    "2026-12-03,84,2,,,,,,\n2026-12-04,64,2,580,18,1,35,54,60\n")
        scrivi_json(f"{d}/search-console/2026-12-04.json", {"data": "2026-12-04", "siti": {
            "https://arriva-to.it/": {
                "pagine": [{"page": "https://arriva-to.it/come-arrivare/", "clic": 2, "impressioni": 40, "ctr": 0.05, "posizione": 2.5}],
                "dettaglio": [{"query": "gtt tempo reale", "page": "https://arriva-to.it/", "country": "ita", "device": "MOBILE",
                               "clic": 1, "impressioni": 30, "ctr": 0.03, "posizione": 6.0}]}}})
        scrivi_json(f"{d}/cloudflare/2026-12-04.json", {"data": "2026-12-04", "righe": [
            {"percorso": "/", "provenienza": "", "dispositivo": "mobile", "paese": "IT", "pagine_viste": 5, "visite": 4},
            {"percorso": "/", "provenienza": "l.instagram.com", "dispositivo": "mobile", "paese": "IT", "pagine_viste": 2, "visite": 2}]})
        scrivi_json(f"{d}/instagram/1.json", {"media_id": "1", "coda": "2026-12-01-gita", "tipo": "FEED", "permalink": "https://www.instagram.com/p/AAA/",
                                              "pubblicato": "2026-12-01T09:00:00+0000",
                                              "misure": {"2026-12-03": {"reach": 50}, "2026-12-05": {"reach": 90, "views": 150, "saved": 2, "shares": 1}}})
        scrivi_json(f"{d}/instagram/2.json", {"media_id": "2", "coda": None, "tipo": "STORY", "permalink": "https://www.instagram.com/s/x",
                                              "pubblicato": "2026-12-04T09:00:00+0000", "misure": {"2026-12-05": {"reach": 9}}})

    def test_dati(self):
        D = cruscotto.dati(f"{self.r}/dati", dt.date(2026, 12, 5))
        self.assertEqual([g["data"] for g in D["giorni"]], ["2026-12-03", "2026-12-04"])
        # Le storie non entrano: spariscono dopo 24 ore e non hanno un link stabile.
        self.assertEqual(D["post"], [{"post": "2026-12-01-gita", "pubblicato": "2026-12-01", "tipo": "post", "copertura": 90,
                                      "visualizzazioni": 150, "salvati": 2, "condivisioni": 1, "misurato_il": "2026-12-05",
                                      "link": "https://www.instagram.com/p/AAA/"}])
        self.assertEqual(D["prov"], [{"provenienza": "(diretto)", "visite": 4}, {"provenienza": "l.instagram.com", "visite": 2}])
        self.assertEqual(D["pag"], [{"pagina": "/come-arrivare/", "impressioni": 40, "clic": 2, "posizione_media": 2.5}])
        self.assertEqual(D["ricerche"], [{"ricerca": "gtt tempo reale", "impressioni": 30, "clic": 1, "posizione_media": 6.0, "pagina": "/"}])
        self.assertEqual(D["aggiornato"], "2026-12-05")

    def test_pagina(self):
        out = f"{self.r}/docs/index.html"
        self.assertTrue(cruscotto.scrivi(f"{self.r}/dati", out, dt.date(2026, 12, 5)))
        with open(out, encoding="utf-8") as f:
            html = f.read()
        self.assertIn("const D = {", html)
        self.assertNotIn("/*DATI*/", html)
        self.assertFalse(cruscotto.scrivi(f"{self.r}/dati", out, dt.date(2026, 12, 5)))  # niente di nuovo, file intatto

    def test_testo_che_chiude_lo_script_non_rompe_la_pagina(self):
        scrivi_json(f"{self.r}/dati/cloudflare/2026-12-03.json", {"data": "2026-12-03", "righe": [
            {"percorso": "/", "provenienza": "</script><b>", "dispositivo": "mobile", "paese": "IT", "pagine_viste": 1, "visite": 1}]})
        out = f"{self.r}/i.html"
        cruscotto.scrivi(f"{self.r}/dati", out, dt.date(2026, 12, 5))
        with open(out, encoding="utf-8") as f:
            html = f.read()
        # Il testo raccolto non aggiunge chiusure: tante chiusure quante aperture del modello.
        self.assertEqual(html.count("</script>"), html.count("<script>"))
        self.assertIn("<\\/script><b>", html)
