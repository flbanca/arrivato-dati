import datetime as dt
import json
import os
import tempfile
import unittest

from analisi import social as s

D = dt.date


def scrivi(cartella, nome, dati):
    os.makedirs(cartella, exist_ok=True)
    with open(os.path.join(cartella, nome), "w") as f:
        json.dump(dati, f)


class Social(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        # pubblicato alle 23:30 UTC del 30/11 = 00:30 del 1/12 a Torino
        scrivi(self.dir, "1.json", {"media_id": "1", "coda": "2026-12-01-a", "tipo": "FEED", "permalink": "p1",
                                    "pubblicato": "2026-11-30T23:30:00+0000",
                                    "misure": {"2026-12-05": {"reach": 50, "saved": 1}, "2026-12-08": {"reach": 90, "saved": 2},
                                               "2026-12-09": {"reach": 95, "saved": 2}}})
        scrivi(self.dir, "2.json", {"media_id": "2", "coda": None, "tipo": "CAROUSEL_ALBUM", "permalink": "p2",
                                    "pubblicato": "2026-12-03T10:00:00+0000", "misure": {"2026-12-05": {"reach": 200, "saved": 9}}})
        scrivi(self.dir, "3.json", {"media_id": "3", "coda": None, "tipo": "FEED", "permalink": "p3",
                                    "pubblicato": "2026-11-20T10:00:00+0000", "misure": {"2026-11-27": {"reach": 30, "saved": 0}}})
        scrivi(os.path.join(self.dir, "account"), "2026-12-01.json",
               {"data": "2026-12-01", "reach": 100, "profile_views": 4, "website_clicks": 1, "follower_alla_raccolta": 30})
        scrivi(os.path.join(self.dir, "account"), "2026-12-02.json",
               {"data": "2026-12-02", "reach": 80, "profile_views": 6, "website_clicks": 0, "follower_alla_raccolta": 32})

    def test_carica_giorno_di_torino(self):
        p = {x["media_id"]: x for x in s.carica(self.dir)}
        self.assertEqual(p["1"]["giorno"], D(2026, 12, 1))
        self.assertEqual(len(p), 3)  # la cartella account non è un post

    def test_misura_a_sette_giorni(self):
        p = {x["media_id"]: x for x in s.carica(self.dir)}
        m, eta = s.misura_a(p["1"], 7)
        self.assertEqual((m["reach"], eta), (90, 7))       # la prima misura dal 7° giorno in poi
        m, eta = s.misura_a(p["2"], 7)
        self.assertEqual((m["reach"], eta), (200, 2))      # troppo giovane: l'ultima che c'è, con la sua età
        self.assertEqual(s.misura_a({"misure": {}, "giorno": D(2026, 12, 1)}, 7), (None, None))

    def test_della_settimana_e_mediane(self):
        posts = s.carica(self.dir)
        sett = s.della_settimana(posts, [D(2026, 11, 30) + dt.timedelta(days=i) for i in range(7)])
        self.assertEqual(sorted(x["media_id"] for x in sett), ["1", "2"])
        med = s.mediane(posts, D(2026, 12, 6), 28, 7, ["reach", "saved"])
        self.assertEqual(med["FEED"]["reach"], (90 + 30) / 2)
        self.assertEqual(med["CAROUSEL_ALBUM"]["saved"], 9)

    def test_account_settimana(self):
        a = s.account(os.path.join(self.dir, "account"), [D(2026, 12, 1), D(2026, 12, 2), D(2026, 12, 3)])
        self.assertEqual(a, {"giorni": 2, "copertura_somma": 180, "visite_profilo": 10, "tocchi_link": 1, "follower": 32})

    def test_da_approvare(self):
        coda = [
            {"id": "a", "publish_at": "2026-12-08T18:00:00+01:00", "check_before": ["orari"], "status": "scheduled"},
            {"id": "b", "publish_at": "2026-12-08T18:00:00+01:00", "check_before": ["orari"], "approved": True, "status": "scheduled"},
            {"id": "c", "publish_at": "2026-12-20T18:00:00+01:00", "check_before": ["orari"], "status": "scheduled"},
            {"id": "d", "publish_at": "2026-12-09T18:00:00+01:00", "check_before": [], "status": "scheduled"},
            {"id": "e", "publish_at": "2026-12-07T00:30:00+01:00", "check_before": ["foto"], "status": "scheduled"},
        ]
        r = s.da_approvare(coda, D(2026, 12, 7))
        self.assertEqual([(x["id"], x["giorno"], x["controlli"]) for x in r],
                         [("e", D(2026, 12, 7), ["foto"]), ("a", D(2026, 12, 8), ["orari"])])
