import datetime as dt
import json
import os
import tempfile
import unittest
import urllib.parse

from raccolta import inserzioni as ads


def finta(righe_per_pagina):
    """Graph API finta: la valuta dell'account e gli insights per inserzione e per giorno, in più pagine."""
    viste = []

    def http(url, **k):
        u = urllib.parse.urlsplit(url)
        q = dict(urllib.parse.parse_qsl(u.query))
        viste.append((u.path, q))
        if u.path.endswith("/act_1") :
            return {"currency": "EUR", "id": "act_1"}
        if u.path.endswith("/act_1/insights"):
            pagina = int(q.get("after", "0"))
            dopo = {"paging": {"next": url + f"&after={pagina + 1}"}} if pagina + 1 < len(righe_per_pagina) else {}
            return {"data": righe_per_pagina[pagina], **dopo}
        raise AssertionError(url)

    return http, viste


RIGA = {"date_start": "2026-12-04", "date_stop": "2026-12-04", "ad_id": "9", "ad_name": "Gita in tram",
        "campaign_name": "Boost gita", "spend": "3.50", "impressions": "900", "reach": "700", "clicks": "14",
        "inline_link_clicks": "4", "actions": [{"action_type": "link_click", "value": "4"},
                                               {"action_type": "post_engagement", "value": "30"}]}


class Raccolta(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def test_scrive_un_file_per_giorno(self):
        altra = {**RIGA, "date_start": "2026-12-05", "date_stop": "2026-12-05", "spend": "1.20", "clicks": "3", "actions": []}
        http, viste = finta([[RIGA], [altra]])
        scritti = ads.raccogli("1", "TOK", dt.date(2026, 12, 6), self.dir, http)
        self.assertEqual(len(scritti), 2)
        with open(os.path.join(self.dir, "2026-12-04.json")) as f:
            g = json.load(f)
        self.assertEqual(g, {"data": "2026-12-04", "valuta": "EUR", "righe": [{
            "annuncio": "Gita in tram", "campagna": "Boost gita", "id": "9", "spesa": 3.5, "impressioni": 900,
            "copertura": 700, "clic": 14, "clic_link": 4, "azioni": {"link_click": 4, "post_engagement": 30}}]})
        # Prima raccolta: tutto lo storico; per inserzione e per giorno.
        q = [q for p, q in viste if p.endswith("/insights")][0]
        self.assertEqual(q["level"], "ad")
        self.assertEqual(q["time_increment"], "1")
        self.assertEqual(json.loads(q["time_range"]), {"since": ads.INIZIO.isoformat(), "until": "2026-12-05"})

    def test_poi_rilegge_solo_gli_ultimi_giorni(self):
        http, _ = finta([[RIGA]])
        ads.raccogli("1", "TOK", dt.date(2026, 12, 6), self.dir, http)
        http, viste = finta([[]])
        ads.raccogli("1", "TOK", dt.date(2026, 12, 20), self.dir, http)
        q = [q for p, q in viste if p.endswith("/insights")][0]
        # Meta corregge i numeri per qualche giorno: si rileggono gli ultimi 7.
        self.assertEqual(json.loads(q["time_range"]), {"since": "2026-12-12", "until": "2026-12-19"})

    def test_giorno_senza_inserzioni_non_scrive_niente(self):
        http, _ = finta([[]])
        self.assertEqual(ads.raccogli("1", "TOK", dt.date(2026, 12, 6), self.dir, http), [])


if __name__ == "__main__":
    unittest.main()
