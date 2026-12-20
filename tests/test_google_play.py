import datetime as dt
import json
import os
import tempfile
import unittest
import urllib.parse

from raccolta import google_play as gp
from raccolta.comune import ErroreFonte

PKG = "it.flbanca.arrivato"
INSTALLAZIONI = ("Date,Package name,Daily Device Installs,Daily Device Uninstalls,Daily Device Upgrades,Total User Installs,"
                 "Daily User Installs,Daily User Uninstalls,Active Device Installs,Install events,Update events,Uninstall events\n"
                 f"2026-12-14,{PKG},0,0,0,0,0,0,13,0,0,0\n"
                 f"2026-12-15,{PKG},2,1,1,5,3,1,14,2,1,1\n")
SCHEDA = ("Date,Package name,Traffic source,Search term,UTM source,UTM campaign,Store listing acquisitions,Store listing visitors,"
          "Store listing conversion rate\n"
          f"2026-12-15,{PKG},Other,Other,meta,meta-android-dic26,1,4,0.25\n"
          f"2026-12-15,{PKG},Google Play search,arrivato,Other,Other,2,3,0.67\n")
CRASH = f"Date,Package Name,Daily Crashes,Daily ANRs\n2026-12-09,{PKG},1,0\n"


def finto_archivio(file):
    """file: nome nell'archivio -> testo. Google li manda in UTF-16 con BOM."""
    chiamate = []

    def http(url, metodo="GET", intestazioni=None, **k):
        assert intestazioni["Authorization"] == "Bearer T"
        chiamate.append(url)
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        return {"items": [{"name": n} for n in sorted(file) if n.startswith(q["prefix"][0])]}

    def scarica(url, token):
        assert token == "T"
        nome = urllib.parse.unquote(url.split("/o/")[1].split("?")[0])
        chiamate.append(nome)
        return file[nome].encode("utf-16")

    return http, scarica, chiamate


class GooglePlay(unittest.TestCase):
    def test_mesi_letti(self):
        self.assertEqual(gp.mesi(dt.date(2026, 12, 20)), ["202611", "202612"])
        self.assertEqual(gp.mesi(dt.date(2027, 1, 3)), ["202612", "202701"])

    def test_testo_utf16_e_utf8(self):
        self.assertEqual(gp.testo("a,b\n".encode("utf-16")), "a,b\n")
        self.assertEqual(gp.testo("a,b\n".encode("utf-8-sig")), "a,b\n")

    def test_raccogli_scrive_un_file_per_giorno(self):
        http, scarica, chiamate = finto_archivio({
            f"stats/installs/installs_{PKG}_202612_overview.csv": INSTALLAZIONI,
            f"stats/installs/installs_{PKG}_202612_country.csv": "non letto",
            f"stats/store_performance/store_performance_{PKG}_202612_traffic_source.csv": SCHEDA,
            f"stats/crashes/crashes_{PKG}_202612_overview.csv": CRASH,
        })
        with tempfile.TemporaryDirectory() as r:
            scritti = gp.raccogli("T", r, dt.date(2026, 12, 20), http, scarica)
            self.assertEqual(sorted(scritti), ["crash/2026-12-09", "installazioni/2026-12-14", "installazioni/2026-12-15", "scheda/2026-12-15"])
            with open(os.path.join(r, "installazioni", "2026-12-15.json")) as f:
                self.assertEqual(json.load(f), {"data": "2026-12-15", "installazioni_utente": 3, "disinstallazioni_utente": 1,
                                                "installazioni_dispositivo": 2, "aggiornamenti": 1, "dispositivi_attivi": 14})
            with open(os.path.join(r, "scheda", "2026-12-15.json")) as f:
                self.assertEqual(json.load(f), {"data": "2026-12-15", "righe": [
                    {"fonte": "Other", "ricerca": "Other", "utm_source": "meta", "utm_campaign": "meta-android-dic26", "acquisizioni": 1, "visitatori": 4},
                    {"fonte": "Google Play search", "ricerca": "arrivato", "utm_source": "Other", "utm_campaign": "Other", "acquisizioni": 2, "visitatori": 3}]})
            with open(os.path.join(r, "crash", "2026-12-09.json")) as f:
                self.assertEqual(json.load(f), {"data": "2026-12-09", "crash": 1, "anr": 0})
            # Seconda raccolta senza novità: nessun file cambia.
            self.assertEqual(gp.raccogli("T", r, dt.date(2026, 12, 20), http, scarica), [])
        self.assertNotIn(f"stats/installs/installs_{PKG}_202612_country.csv", chiamate)

    def test_archivio_vuoto_e_errore(self):
        http, scarica, _ = finto_archivio({})
        with tempfile.TemporaryDirectory() as r, self.assertRaises(ErroreFonte):
            gp.raccogli("T", r, dt.date(2026, 12, 20), http, scarica)

    def test_colonna_cambiata_e_errore(self):
        http, scarica, _ = finto_archivio({f"stats/installs/installs_{PKG}_202612_overview.csv": "Date,Altro\n2026-12-15,1\n"})
        with tempfile.TemporaryDirectory() as r, self.assertRaises(ErroreFonte) as e:
            gp.raccogli("T", r, dt.date(2026, 12, 20), http, scarica)
        self.assertIn("Daily User Installs", str(e.exception))


if __name__ == "__main__":
    unittest.main()
