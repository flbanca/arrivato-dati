# tests/test_meta.py
import datetime as dt
import json
import os
import tempfile
import unittest
import urllib.parse

from raccolta import meta
from raccolta.comune import ErroreFonte


def parti(url):
    u = urllib.parse.urlsplit(url)
    return u.path.split("/v27.0/")[-1], dict(urllib.parse.parse_qsl(u.query))


class FintaMeta:
    """Risponde come la Graph API; 'saved' non è disponibile per le storie."""

    def __init__(self):
        self.chiamate = []

    def __call__(self, url, **k):
        if url == meta.CODA:
            return {"posts": [{"id": "2026-12-05-villaggio", "result": {"ig": {"id": "111"}, "fb": {"id": "999_222"}}}]}
        percorso, q = parti(url)
        self.chiamate.append((percorso, q))
        if percorso == "IG/media":
            return {"data": [{"id": "111", "timestamp": "2026-12-04T17:15:00+0000", "media_product_type": "FEED", "permalink": "https://instagram.com/p/a"},
                             {"id": "333", "timestamp": "2026-09-01T10:00:00+0000", "media_product_type": "FEED", "permalink": "https://instagram.com/p/old"}]}
        if percorso == "IG/stories":
            return {"data": [{"id": "444", "timestamp": "2026-12-04T17:25:00+0000", "media_product_type": "STORY", "permalink": "https://instagram.com/s/b"}]}
        if percorso.endswith("/insights") and percorso.startswith("444"):
            if "saved" in q["metric"].split(","):
                raise ErroreFonte('GET x: HTTP 400 {"error":{"message":"(#100) metric[4] must be one of the following values: reach, views, replies, shares, total_interactions"}}')
            return {"data": [{"name": m, "values": [{"value": 5}]} for m in q["metric"].split(",")]}
        if percorso.endswith("/insights") and percorso.startswith("111"):
            return {"data": [{"name": m, "values": [{"value": 10}]} for m in q["metric"].split(",")]}
        if percorso == "IG/insights":
            return {"data": [{"name": m, "total_value": {"value": 7}} for m in q["metric"].split(",")]}
        if percorso == "IG":
            return {"followers_count": 120}
        if percorso == "PAGE":
            return {"access_token": "PAGETOKEN"}
        if percorso == "PAGE/posts":
            assert q["access_token"] == "PAGETOKEN"
            return {"data": [{"id": "999_222", "created_time": "2026-12-04T17:15:00+0000", "permalink_url": "https://facebook.com/x",
                              "shares": {"count": 2}, "comments": {"summary": {"total_count": 1}}, "reactions": {"summary": {"total_count": 4}}}]}
        raise AssertionError(f"chiamata inattesa {percorso}")


class Instagram(unittest.TestCase):
    def test_post_recenti_storie_e_account(self):
        api = FintaMeta()
        with tempfile.TemporaryDirectory() as d:
            scritti = meta.raccogli_instagram("IG", "T", dt.date(2026, 12, 5), d, api)
            self.assertEqual(sorted(scritti), ["111", "444", "account"])
            with open(os.path.join(d, "111.json")) as f:
                post = json.load(f)
            self.assertEqual(post["coda"], "2026-12-05-villaggio")
            self.assertEqual(post["misure"]["2026-12-05"]["reach"], 10)
            with open(os.path.join(d, "444.json")) as f:
                storia = json.load(f)
            self.assertNotIn("saved", storia["misure"]["2026-12-05"])
            self.assertFalse(os.path.exists(os.path.join(d, "333.json")))  # oltre 30 giorni
            with open(os.path.join(d, "account", "2026-12-04.json")) as f:
                account = json.load(f)
            self.assertEqual(account["profile_views"], 7)
            self.assertEqual(account["follower_alla_raccolta"], 120)

    def test_post_pubblicato_a_mano_riconosciuto_dalla_didascalia(self):
        class ConManuale(FintaMeta):
            def __call__(self, url, **k):
                if url == meta.CODA:
                    return {"posts": [{"id": "2026-11-17-intro", "caption": "Ciao Torino. Questa è arrivaTO.\n\nTi dice quando passa il bus."},
                                      {"id": "2026-11-17-count", "caption": "Porta Nuova, linea 9 per Barriera Lanzo: tra 2 minuti."}]}
                percorso, q = parti(url)
                if percorso == "IG/media":
                    self.chiamate.append((percorso, q))
                    return {"data": [{"id": "111", "timestamp": "2026-12-04T17:15:00+0000", "media_product_type": "FEED",
                                      "permalink": "https://instagram.com/p/a", "caption": "Ciao  Torino.\nQuesta è arrivaTO.\n\nTi dice quando passa il bus."}]}
                if percorso == "IG/stories":
                    return {"data": []}
                return super().__call__(url, **k)
        api = ConManuale()
        with tempfile.TemporaryDirectory() as d:
            # Già salvato da una raccolta precedente, senza coda: viene completato.
            with open(os.path.join(d, "111.json"), "w") as f:
                json.dump({"media_id": "111", "coda": None, "tipo": "FEED", "pubblicato": "2026-12-04T17:15:00+0000",
                           "permalink": "https://instagram.com/p/a", "misure": {}}, f)
            meta.raccogli_instagram("IG", "T", dt.date(2026, 12, 5), d, api)
            with open(os.path.join(d, "111.json")) as f:
                post = json.load(f)
            self.assertEqual(post["coda"], "2026-11-17-intro")
            self.assertNotIn("caption", post)  # la didascalia serve solo al confronto
            self.assertIn("caption", api.chiamate[0][1]["fields"])

    def test_misure_si_accumulano_per_giorno(self):
        api = FintaMeta()
        with tempfile.TemporaryDirectory() as d:
            meta.raccogli_instagram("IG", "T", dt.date(2026, 12, 5), d, api)
            meta.raccogli_instagram("IG", "T", dt.date(2026, 12, 6), d, api)
            with open(os.path.join(d, "111.json")) as f:
                self.assertEqual(sorted(json.load(f)["misure"]), ["2026-12-05", "2026-12-06"])

    def test_insights_ripiego_senza_metrica_rifiutata(self):
        valori, mancanti = meta.insights("444/insights", ["reach", "saved"], "T", FintaMeta())
        self.assertEqual(valori, {"reach": 5})
        self.assertEqual(mancanti, ["saved"])

    def test_insights_ripiego_messaggio_generico(self):
        def http(url, **k):
            q = parti(url)[1]
            if "saved" in q["metric"].split(","):
                raise ErroreFonte('GET x: HTTP 400 {"error":{"message":"(#100) The metric saved is not supported"}}')
            return {"data": [{"name": m, "values": [{"value": 3}]} for m in q["metric"].split(",")]}

        valori, mancanti = meta.insights("111/insights", ["reach", "saved"], "T", http)
        self.assertEqual(valori, {"reach": 3})
        self.assertEqual(mancanti, ["saved"])

    def test_insights_nome_contenuto_in_un_altro_va_tolto(self):
        def http(url, **k):
            q = parti(url)[1]
            if "views" in q["metric"].split(","):
                raise ErroreFonte('GET x: HTTP 400 {"error":{"message":"(#100) metric[1] must be one of the following values: reach, profile_views."}}')
            return {"data": [{"name": m, "values": [{"value": 1}]} for m in q["metric"].split(",")]}

        valori, mancanti = meta.insights("111/insights", ["reach", "views"], "T", http)
        self.assertEqual(valori, {"reach": 1})
        self.assertEqual(mancanti, ["views"])

    def test_insights_errore_su_altro_parametro_si_propaga(self):
        def http(url, **k):
            raise ErroreFonte('GET x: HTTP 400 {"error":{"message":"(#100) period must be one of the following values: day, lifetime"}}')

        with self.assertRaises(ErroreFonte):
            meta.insights("IG/insights", ["reach", "views"], "T", http)

    def test_storia_scaduta_non_ferma_la_raccolta(self):
        base = FintaMeta()

        def http(url, **k):
            if url != meta.CODA and parti(url)[0] == "444/insights":
                raise ErroreFonte('GET x: HTTP 400 {"error":{"message":"Unsupported get request. Object with ID 444 does not exist"}}')
            return base(url, **k)

        with tempfile.TemporaryDirectory() as d:
            scritti = meta.raccogli_instagram("IG", "T", dt.date(2026, 12, 5), d, http)
            self.assertEqual(sorted(scritti), ["111", "account"])
            self.assertFalse(os.path.exists(os.path.join(d, "444.json")))
            with open(os.path.join(d, "account", "2026-12-04.json")) as f:
                self.assertEqual(json.load(f)["non_misurati"], ["444"])

    def test_paginazione_si_ferma_oltre_la_finestra(self):
        base = FintaMeta()
        richieste = []

        def http(url, **k):
            richieste.append(url)
            if url == "PAGINA2":
                raise AssertionError("seconda pagina richiesta")
            if url != meta.CODA and parti(url)[0] == "IG/media":
                r = base(url, **k)
                r["paging"] = {"next": "PAGINA2"}
                return r
            return base(url, **k)

        with tempfile.TemporaryDirectory() as d:
            meta.raccogli_instagram("IG", "T", dt.date(2026, 12, 5), d, http)
        self.assertNotIn("PAGINA2", richieste)


class Facebook(unittest.TestCase):
    def test_post_della_pagina(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(meta.raccogli_facebook("PAGE", "T", dt.date(2026, 12, 5), d, FintaMeta()), ["999_222"])
            with open(os.path.join(d, "999_222.json")) as f:
                post = json.load(f)
            self.assertEqual(post["coda"], "2026-12-05-villaggio")
            self.assertEqual(post["misure"]["2026-12-05"], {"reazioni": 4, "commenti": 1, "condivisioni": 2})
