import csv
import os
import tempfile
import unittest

from raccolta import conteggi
from raccolta.comune import scrivi_json


class Conteggi(unittest.TestCase):
    def test_una_riga_per_giorno_con_buchi_vuoti(self):
        with tempfile.TemporaryDirectory() as r:
            scrivi_json(f"{r}/search-console/2026-12-03.json", {"data": "2026-12-03", "siti": {
                "https://arriva-to.it/": {"pagine": [{"page": "a", "clic": 2, "impressioni": 50, "ctr": 0, "posizione": 1}], "dettaglio": []},
                "https://arrivato.flbanca.it/": {"pagine": [{"page": "b", "clic": 1, "impressioni": 10, "ctr": 0, "posizione": 1}], "dettaglio": []}}})
            scrivi_json(f"{r}/instagram/account/2026-12-04.json", {"data": "2026-12-04", "reach": 300, "profile_views": 12, "website_clicks": 3, "follower_alla_raccolta": 120})
            scrivi_json(f"{r}/cloudflare/2026-12-04.json", {"data": "2026-12-04", "righe": [{"visite": 9, "pagine_viste": 12}, {"visite": 3, "pagine_viste": 3}]})
            self.assertTrue(conteggi.scrivi(r))
            with open(os.path.join(r, "conteggi.csv")) as f:
                righe = f.read().splitlines()
            self.assertEqual(righe[0], ",".join(conteggi.CAMPI))
            self.assertEqual(righe[1], "2026-12-03,60,3,,,,,,,,,,")
            self.assertEqual(righe[2], "2026-12-04,,,300,12,3,120,12,15,,,,")
            self.assertFalse(conteggi.scrivi(r))

    def test_search_console_senza_righe_non_e_zero(self):
        with tempfile.TemporaryDirectory() as r:
            scrivi_json(f"{r}/search-console/2026-12-04.json", {"data": "2026-12-04", "siti": {
                "https://arriva-to.it/": {"pagine": [], "dettaglio": []}}})
            scrivi_json(f"{r}/cloudflare/2026-12-04.json", {"data": "2026-12-04", "righe": [{"visite": 9, "pagine_viste": 12}]})
            conteggi.scrivi(r)
            with open(os.path.join(r, "conteggi.csv")) as f:
                righe = f.read().splitlines()
            self.assertEqual(righe[1], "2026-12-04,,,,,,,9,12,,,,")

    def test_app_store(self):
        with tempfile.TemporaryDirectory() as r:
            scrivi_json(f"{r}/app-store/download/2026-12-05.json", {"data": "2026-12-05", "elaborato": "2026-12-07", "righe": [
                {"Download Type": "First-time Download", "Source Type": "Web referrer", "Device": "iPhone", "conteggi": 4},
                {"Download Type": "First-time download", "Source Type": "App Store search", "Device": "iPhone", "conteggi": 2},
                {"Download Type": "Auto-update", "Source Type": "Unavailable", "Device": "iPhone", "conteggi": 40}]})
            scrivi_json(f"{r}/app-store/scheda/2026-12-05.json", {"data": "2026-12-05", "elaborato": "2026-12-07", "righe": [
                {"Event": "Page view", "Source Type": "Web referrer", "conteggi": 30, "unici": 20},
                {"Event": "Impression", "Source Type": "App Store search", "conteggi": 90, "unici": 70}]})
            conteggi.scrivi(r)
            with open(os.path.join(r, "conteggi.csv")) as f:
                righe = f.read().splitlines()
            self.assertEqual(righe[1], "2026-12-05,,,,,,,,,6,30,,")

    def test_google_play(self):
        with tempfile.TemporaryDirectory() as r:
            scrivi_json(f"{r}/google-play/installazioni/2026-12-15.json", {"data": "2026-12-15", "installazioni_utente": 3,
                        "disinstallazioni_utente": 1, "installazioni_dispositivo": 4, "aggiornamenti": 2, "dispositivi_attivi": 14})
            scrivi_json(f"{r}/google-play/scheda/2026-12-15.json", {"data": "2026-12-15", "righe": [
                {"fonte": "Other", "ricerca": "Other", "utm_source": "meta", "utm_campaign": "meta-android-dic26", "acquisizioni": 1, "visitatori": 4},
                {"fonte": "Google Play search", "ricerca": "arrivato", "utm_source": "Other", "utm_campaign": "Other", "acquisizioni": 2, "visitatori": 3}]})
            conteggi.scrivi(r)
            with open(os.path.join(r, "conteggi.csv")) as f:
                righe = f.read().splitlines()
            self.assertEqual(righe[1], "2026-12-15,,,,,,,,,,,3,7")

    def test_i_report_di_vendita_vincono_e_portano_la_storia(self):
        with tempfile.TemporaryDirectory() as r:
            scrivi_json(f"{r}/app-store/download/2026-12-05.json", {"data": "2026-12-05", "elaborato": "2026-12-07", "righe": [
                {"Download Type": "First-time download", "Source Type": "App Store search", "Device": "iPhone", "conteggi": 2}]})
            scrivi_json(f"{r}/app-store/vendite/2026-12-05.json", {"data": "2026-12-05", "righe": [
                {"tipo": "nuovo", "dispositivo": "iPhone", "unita": 3}, {"tipo": "aggiornamento", "dispositivo": "iPhone", "unita": 9}]})
            scrivi_json(f"{r}/app-store/vendite/2026-11-17.json", {"data": "2026-11-17", "righe": [
                {"tipo": "nuovo", "dispositivo": "iPhone", "unita": 11}]})
            conteggi.scrivi(r)
            with open(f"{r}/conteggi.csv", encoding="utf-8") as f:
                righe = {x["data"]: x["app_primi_download"] for x in csv.DictReader(f)}
        self.assertEqual(righe, {"2026-11-17": "11", "2026-12-05": "3"})

