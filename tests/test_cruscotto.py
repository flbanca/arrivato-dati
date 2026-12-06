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
                                      "link": "https://www.instagram.com/p/AAA/", "immagine": None, "titolo": None}])
        self.assertEqual(D["prov"], [{"provenienza": "(diretto)", "visite": 4}, {"provenienza": "l.instagram.com", "visite": 2}])
        self.assertEqual(D["ai"], [])
        self.assertEqual(D["pag"], [{"pagina": "/come-arrivare/", "impressioni": 40, "clic": 2, "posizione_media": 2.5}])
        self.assertEqual(D["ricerche"], [{"ricerca": "gtt tempo reale", "impressioni": 30, "clic": 1, "posizione_media": 6.0, "pagina": "/"}])
        self.assertEqual(D["aggiornato"], "2026-12-05")

    def test_facebook(self):
        d = f"{self.r}/dati"
        scrivi_json(f"{d}/facebook/P_1.json", {"post_id": "P_1", "coda": "2026-12-01-gita", "permalink": "https://www.facebook.com/x/posts/1",
                                               "pubblicato": "2026-12-01T10:00:00+0000",
                                               "misure": {"2026-12-04": {"reazioni": 1}, "2026-12-05": {"reazioni": 3, "commenti": 1, "condivisioni": 2}}})
        scrivi_json(f"{d}/facebook/P_2.json", {"post_id": "P_2", "coda": None, "permalink": "https://www.facebook.com/x/posts/2",
                                               "pubblicato": "2026-12-02T10:00:00+0000", "misure": {}})
        coda = [{"id": "2026-12-01-gita", "type": "carousel", "images": ["img/gita-01.jpg"], "caption": "Gita in tram."}]
        fb = cruscotto.dati(d, dt.date(2026, 12, 5), coda)["fb"]
        self.assertEqual(fb, [{"pubblicato": "2026-12-01", "reazioni": 3, "commenti": 1, "condivisioni": 2, "misurato_il": "2026-12-05",
                               "link": "https://www.facebook.com/x/posts/1", "immagine": "https://arriva-to.it/social/img/gita-01.jpg",
                               "titolo": "Gita in tram"}])

    def test_app_store(self):
        d = f"{self.r}/dati"
        self.assertEqual(cruscotto.dati(d, dt.date(2026, 12, 5))["app"], {"fonti": [], "campagne": []})
        scrivi_json(f"{d}/app-store/download/2026-12-04.json", {"data": "2026-12-04", "elaborato": "2026-12-06", "righe": [
            {"Download Type": "First-time Download", "Source Type": "Web referrer", "Device": "iPhone", "conteggi": 4},
            {"Download Type": "First-time Download", "Source Type": "App Store search", "Device": "iPad", "conteggi": 6},
            {"Download Type": "Auto-update", "Source Type": "Unavailable", "Device": "iPhone", "conteggi": 40}]})
        scrivi_json(f"{d}/app-store/download-campagne/2026-12-04.json", {"data": "2026-12-04", "elaborato": "2026-12-06", "righe": [
            {"Campaign": "sito-home", "Download Type": "First-time Download", "conteggi": 5},
            {"Campaign": "", "Download Type": "First-time Download", "conteggi": 9}]})
        scrivi_json(f"{d}/app-store/scheda-campagne/2026-12-04.json", {"data": "2026-12-04", "elaborato": "2026-12-06", "righe": [
            {"Campaign": "sito-home", "Event": "Page view", "conteggi": 12, "unici": 10},
            {"Campaign": "locali", "Event": "Page view", "conteggi": 6, "unici": 5}]})
        app = cruscotto.dati(d, dt.date(2026, 12, 5))["app"]
        self.assertEqual(app["fonti"], [{"fonte": "App Store search", "download": 6}, {"fonte": "Web referrer", "download": 4}])
        # Senza campagna = non arriva da un nostro link: non è una sezione del sito.
        self.assertEqual(app["campagne"], [{"campagna": "sito-home", "download": 5, "viste": 12},
                                           {"campagna": "locali", "download": 0, "viste": 6}])

    def test_miniatura_e_titolo_dalla_coda(self):
        coda = [{"id": "2026-12-01-gita", "type": "carousel", "images": ["img/gita-01.jpg", "img/gita-02.jpg"],
                 "caption": "Gita in tram della domenica: il 13 da piazza Castello alla Gran Madre, poi su ai Cappuccini.\n\n1. Sali..."},
                {"id": "altro", "image": "../segreto.jpg", "caption": "x"}]
        p = cruscotto.dati(f"{self.r}/dati", dt.date(2026, 12, 5), coda)["post"][0]
        # L'immagine viene dal nostro sito: i link alle immagini di Instagram scadono.
        self.assertEqual(p["immagine"], "https://arriva-to.it/social/img/gita-01.jpg")
        self.assertEqual(p["tipo"], "carosello")  # per Instagram era FEED
        self.assertEqual(p["titolo"], "Gita in tram della domenica: il 13 da piazza Castello alla Gran…")
        self.assertEqual(cruscotto._dalla_coda(coda)["altro"]["immagine"], None)  # percorso strano: niente miniatura
        self.assertEqual(cruscotto._dalla_coda([{"id": "r", "cover": "img/c.jpg", "video": "video/v.mp4"}])["r"]["immagine"],
                         "https://arriva-to.it/social/img/c.jpg")
        lungo = "Weekend a Torino tra mercatini mostre concerti e passeggiate lungo il fiume con tutta la famiglia e gli amici"
        self.assertEqual(cruscotto._titolo(lungo), "Weekend a Torino tra mercatini mostre concerti e passeggiate lungo il…")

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
