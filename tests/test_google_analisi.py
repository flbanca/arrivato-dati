import datetime as dt
import json
import os
import tempfile
import unittest

from analisi import google as g

D = dt.date
SOGLIE = {"impressioni_min_28g": 100, "ctr_basso": 0.02, "posizione_da": 8, "posizione_a": 20, "query_min_28g": 20}


def scrivi(cartella, giorno, siti):
    with open(os.path.join(cartella, f"{giorno}.json"), "w") as f:
        json.dump({"data": giorno, "siti": siti}, f)


class Google(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        scrivi(self.dir, "2026-12-01", {
            "https://arrivato.flbanca.it/": {
                "pagine": [{"page": "https://arrivato.flbanca.it/come-arrivare/inalpi-arena.html",
                            "impressioni": 10, "clic": 1, "ctr": 0.1, "posizione": 4.0}],
                "dettaglio": [{"query": "come arrivare inalpi arena", "page": "https://arrivato.flbanca.it/come-arrivare/inalpi-arena.html",
                               "country": "ita", "device": "MOBILE", "impressioni": 6, "clic": 1, "ctr": 0.16, "posizione": 3.0}]},
            "https://arriva-to.it/": {
                "pagine": [{"page": "https://arriva-to.it/come-arrivare/inalpi-arena.html",
                            "impressioni": 30, "clic": 0, "ctr": 0.0, "posizione": 8.0}],
                "dettaglio": [{"query": "come arrivare inalpi arena", "page": "https://arriva-to.it/come-arrivare/inalpi-arena.html",
                               "country": "ita", "device": "DESKTOP", "impressioni": 4, "clic": 0, "ctr": 0.0, "posizione": 9.0},
                              {"query": "arrivi gtt", "page": "https://arriva-to.it/",
                               "country": "ita", "device": "MOBILE", "impressioni": 25, "clic": 0, "ctr": 0.0, "posizione": 12.0}]},
        })
        scrivi(self.dir, "2026-12-02", {"https://arriva-to.it/": {"pagine": [], "dettaglio": []}})

    def test_percorso_e_guida(self):
        self.assertEqual(g.percorso("https://arrivato.flbanca.it/come-arrivare/x.html"), "/come-arrivare/x.html")
        self.assertEqual(g.percorso("https://arriva-to.it"), "/")
        self.assertTrue(g.e_guida("/come-arrivare/inalpi-arena.html"))
        self.assertFalse(g.e_guida("/come-arrivare/"))
        self.assertFalse(g.e_guida("/"))

    def test_per_pagina_unisce_i_domini_e_pesa_la_posizione(self):
        p = g.per_pagina(self.dir, [D(2026, 12, 1), D(2026, 12, 2), D(2026, 12, 3)])
        v = p["/come-arrivare/inalpi-arena.html"]
        self.assertEqual((v["impressioni"], v["clic"]), (40, 1))
        self.assertAlmostEqual(v["ctr"], 0.025)
        self.assertAlmostEqual(v["posizione"], (4.0 * 10 + 8.0 * 30) / 40)

    def test_per_query_somma_e_pagina_principale(self):
        q = g.per_query(self.dir, [D(2026, 12, 1)])
        v = q["come arrivare inalpi arena"]
        self.assertEqual((v["impressioni"], v["clic"], v["pagina"]), (10, 1, "/come-arrivare/inalpi-arena.html"))
        self.assertAlmostEqual(v["posizione"], (3.0 * 6 + 9.0 * 4) / 10)
        self.assertEqual(q["arrivi gtt"]["pagina"], "/")

    def test_totali_e_giorni_con_dati(self):
        t = g.totali(g.per_pagina(self.dir, [D(2026, 12, 1)]))
        self.assertEqual((t["impressioni"], t["clic"]), (40, 1))
        self.assertEqual(g.giorni_con_dati(self.dir, [D(2026, 12, 1), D(2026, 12, 2), D(2026, 12, 3)]), 1)
        self.assertEqual(g.totali({}), {"impressioni": 0, "clic": 0, "ctr": 0.0, "posizione": None})

    def test_opportunita_sopra_soglia(self):
        pagine = {"/come-arrivare/a.html": {"impressioni": 150, "clic": 1, "ctr": 1 / 150, "posizione": 5.0},
                  "/come-arrivare/b.html": {"impressioni": 120, "clic": 6, "ctr": 0.05, "posizione": 11.0},
                  "/come-arrivare/c.html": {"impressioni": 40, "clic": 0, "ctr": 0.0, "posizione": 12.0}}
        query = {"arrivi gtt": {"impressioni": 25, "clic": 0, "ctr": 0.0, "posizione": 12.0, "pagina": "/"},
                 "inalpi arena bus": {"impressioni": 30, "clic": 0, "ctr": 0.0, "posizione": 9.0, "pagina": "/come-arrivare/a.html"},
                 "rara": {"impressioni": 3, "clic": 0, "ctr": 0.0, "posizione": 30.0, "pagina": "/"}}
        o = g.opportunita(pagine, query, SOGLIE)
        self.assertIn(("ctr_basso", "/come-arrivare/a.html"), [(x["tipo"], x.get("pagina")) for x in o])
        self.assertIn(("posizione", "/come-arrivare/b.html"), [(x["tipo"], x.get("pagina")) for x in o])
        self.assertNotIn("/come-arrivare/c.html", [x.get("pagina") for x in o])  # sotto le 100 impressioni
        self.assertEqual([x["query"] for x in o if x["tipo"] == "query_senza_guida"], ["arrivi gtt"])
