import base64
import datetime as dt
import gzip
import json
import os
import subprocess
import tempfile
import unittest

from raccolta import app_store as asc


def b64d(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


class Jwt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.priv = os.path.join(cls.dir.name, "k.p8")
        cls.pub = os.path.join(cls.dir.name, "p.pem")
        subprocess.run(["openssl", "genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256", "-out", cls.priv],
                       check=True, capture_output=True)
        subprocess.run(["openssl", "pkey", "-in", cls.priv, "-pubout", "-out", cls.pub], check=True, capture_output=True)
        with open(cls.priv) as f:
            cls.pem = f.read()

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def test_jwt_es256_verificabile(self):
        jwt = asc.jwt_firmato(self.pem, "KEY1234567", "issuer-uuid", 1_700_000_000)
        testa, corpo, firma = jwt.split(".")
        self.assertEqual(json.loads(b64d(testa)), {"alg": "ES256", "kid": "KEY1234567", "typ": "JWT"})
        self.assertEqual(json.loads(b64d(corpo)),
                         {"iss": "issuer-uuid", "iat": 1_700_000_000, "exp": 1_700_000_000 + 1200, "aud": "appstoreconnect-v1"})
        raw = b64d(firma)
        self.assertEqual(len(raw), 64)  # JWS ES256: r||s, 32 byte ciascuno, non DER
        sig = os.path.join(self.dir.name, "s.der")
        with open(sig, "wb") as f:
            f.write(asc.der_da_raw(raw))
        ok = subprocess.run(["openssl", "dgst", "-sha256", "-verify", self.pub, "-signature", sig],
                            input=f"{testa}.{corpo}".encode(), capture_output=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)

    def test_der_raw_andata_e_ritorno(self):
        for r, s in ((1, 2), (2**255, 2**256 - 1), (0x7F, 0x80)):
            raw = r.to_bytes(32, "big") + s.to_bytes(32, "big")
            self.assertEqual(asc.raw_da_der(asc.der_da_raw(raw)), raw)


TSV = ("Date\tApp Name\tApp Apple Identifier\tDownload Type\tSource Type\tDevice\tCampaign\tCounts\n"
       "2026-12-04\tarrivaTO\t6833643923\tFirst-time Download\tWeb referrer\tiPhone\tsito-home\t3\n"
       "2026-12-04\tarrivaTO\t6833643923\tFirst-time Download\tWeb referrer\tiPhone\tsito-home\t2\n"
       "2026-12-04\tarrivaTO\t6833643923\tAuto-update\tUnavailable\tiPhone\t\t40\n"
       "2026-12-05\tarrivaTO\t6833643923\tFirst-time Download\tApp Store search\tiPad\t\t1\n")


class Righe(unittest.TestCase):
    def test_leggi_gzip_e_tab(self):
        righe = asc.leggi_segmento(gzip.compress(TSV.encode()))
        self.assertEqual(len(righe), 4)
        self.assertEqual(righe[0]["Campaign"], "sito-home")
        self.assertEqual(asc.leggi_segmento(TSV.encode()), righe)  # anche non compresso

    def test_aggrega_per_data(self):
        righe = asc.leggi_segmento(TSV.encode())
        g = asc.aggrega(righe, ["Download Type", "Campaign"])
        self.assertEqual(sorted(g), ["2026-12-04", "2026-12-05"])
        self.assertEqual(g["2026-12-04"], [
            {"Campaign": "", "Download Type": "Auto-update", "conteggi": 40},
            {"Campaign": "sito-home", "Download Type": "First-time Download", "conteggi": 5},
        ])

    def test_unici_sommati_se_ci_sono(self):
        tsv = "Date\tEvent\tSource Type\tCounts\tUnique Counts\n2026-12-04\tPage view\tWeb referrer\t7\t5\n"
        g = asc.aggrega(asc.leggi_segmento(tsv.encode()), ["Event"])
        self.assertEqual(g["2026-12-04"], [{"Event": "Page view", "conteggi": 7, "unici": 5}])


class Scelta(unittest.TestCase):
    def test_sceglie_i_report(self):
        report = [
            {"id": "a", "attributes": {"name": "App Downloads Standard", "category": "COMMERCE"}},
            {"id": "b", "attributes": {"name": "App Downloads Detailed", "category": "COMMERCE"}},
            {"id": "c", "attributes": {"name": "App Store Purchases Standard", "category": "COMMERCE"}},
            {"id": "d", "attributes": {"name": "App Store Discovery and Engagement Standard", "category": "APP_STORE_ENGAGEMENT"}},
            {"id": "e", "attributes": {"name": "App Store Discovery and Engagement Detailed", "category": "APP_STORE_ENGAGEMENT"}},
        ]
        self.assertEqual(asc.scegli_report(report), {"download": "a", "download-campagne": "b", "scheda": "d", "scheda-campagne": "e"})


def api_finta(richieste=None, istanze=None):
    """Finta App Store Connect: una richiesta ONGOING, un report di download con due elaborazioni."""
    visto = []
    richieste = richieste if richieste is not None else [
        {"id": "R1", "attributes": {"accessType": "ONGOING", "stoppedDueToInactivity": False}}]
    istanze = istanze if istanze is not None else [
        {"id": "I1", "attributes": {"granularity": "DAILY", "processingDate": "2026-12-05"}},
        {"id": "I2", "attributes": {"granularity": "DAILY", "processingDate": "2026-12-06"}},
    ]
    vecchio = "Date\tDownload Type\tSource Type\tDevice\tCounts\n2026-12-04\tFirst-time Download\tWeb referrer\tiPhone\t1\n"
    nuovo = ("Date\tDownload Type\tSource Type\tDevice\tCounts\n2026-12-04\tFirst-time Download\tWeb referrer\tiPhone\t4\n"
             "2026-12-05\tFirst-time Download\tApp Store search\tiPhone\t2\n")
    file = {"https://seg/I1": gzip.compress(vecchio.encode()), "https://seg/I2": gzip.compress(nuovo.encode())}

    def http(url, metodo="GET", dati=None, intestazioni=None, **k):
        visto.append((metodo, url, dati))
        assert intestazioni["Authorization"].startswith("Bearer ")
        if "/apps/6833643923/analyticsReportRequests" in url:
            return {"data": richieste, "links": {}}
        if url.endswith("/analyticsReportRequests") and metodo == "POST":
            return {"data": {"id": "R9"}}
        if "/analyticsReportRequests/R1/reports" in url:
            return {"data": [{"id": "D", "attributes": {"name": "App Downloads Standard", "category": "COMMERCE"}}], "links": {}}
        if "/analyticsReports/D/instances" in url:
            return {"data": istanze, "links": {}}
        if "/analyticsReportInstances/" in url:
            i = url.split("/analyticsReportInstances/")[1].split("/")[0]
            return {"data": [{"id": "S" + i, "attributes": {"url": f"https://seg/{i}", "sizeInBytes": len(file[f'https://seg/{i}'])}}]}
        raise AssertionError(url)

    def scarica(url):
        visto.append(("FILE", url, None))
        return file[url]

    return http, scarica, visto


class Raccolta(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def test_la_elaborazione_piu_recente_vince(self):
        http, scarica, visto = api_finta()
        scritti = asc.raccogli("6833643923", "TOKEN", self.dir, http, scarica, dt.date(2026, 12, 6))
        self.assertTrue(scritti)
        with open(os.path.join(self.dir, "download", "2026-12-04.json")) as f:
            g4 = json.load(f)
        # Il 4/12 arriva in entrambe le elaborazioni: vale quella del 6/12 (4), non la somma (5).
        self.assertEqual(g4["elaborato"], "2026-12-06")
        self.assertEqual(g4["righe"], [{"Device": "iPhone", "Download Type": "First-time Download", "Source Type": "Web referrer", "conteggi": 4}])
        self.assertTrue(os.path.exists(os.path.join(self.dir, "download", "2026-12-05.json")))
        with open(os.path.join(self.dir, "report.json")) as f:
            self.assertEqual(json.load(f)["report"], ["App Downloads Standard"])
        # I file dei segmenti si scaricano senza il token (URL già firmati da Apple).
        self.assertIn(("FILE", "https://seg/I2", None), visto)

    def test_elaborazioni_vecchie_saltate_dopo_la_prima_volta(self):
        http, scarica, visto = api_finta()
        asc.raccogli("6833643923", "TOKEN", self.dir, http, scarica, dt.date(2026, 12, 6))
        visto.clear()
        asc.raccogli("6833643923", "TOKEN", self.dir, http, scarica, dt.date(2026, 12, 20))
        self.assertFalse([v for v in visto if v[0] == "FILE"])  # più di 5 giorni fa: già prese

    def test_senza_richiesta_ongoing(self):
        http, scarica, _ = api_finta(richieste=[])
        with self.assertRaises(asc.ErroreFonte) as e:
            asc.raccogli("6833643923", "TOKEN", self.dir, http, scarica, dt.date(2026, 12, 6))
        self.assertIn("Richiesta report App Store", str(e.exception))

    def test_richiesta_ferma_per_inattivita(self):
        http, scarica, _ = api_finta(richieste=[{"id": "R1", "attributes": {"accessType": "ONGOING", "stoppedDueToInactivity": True}}])
        with self.assertRaises(asc.ErroreFonte):
            asc.raccogli("6833643923", "TOKEN", self.dir, http, scarica, dt.date(2026, 12, 6))

    def test_richiedi_crea_solo_se_manca(self):
        http, _, visto = api_finta(richieste=[])
        self.assertEqual(asc.richiedi("6833643923", "TOKEN", http), "R9")
        post = [v for v in visto if v[0] == "POST"][0]
        self.assertEqual(post[2]["data"]["attributes"], {"accessType": "ONGOING"})
        self.assertEqual(post[2]["data"]["relationships"]["app"]["data"], {"type": "apps", "id": "6833643923"})
        http, _, visto = api_finta()
        self.assertEqual(asc.richiedi("6833643923", "TOKEN", http), "R1")
        self.assertFalse([v for v in visto if v[0] == "POST"])


class Richiesta(unittest.TestCase):
    def test_senza_segreti(self):
        from raccolta import richiesta_app_store
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(richiesta_app_store.main({}), 1)
        self.assertIn("mancano i segreti", out.getvalue())

    def test_crea_e_ricorda_di_revocare(self):
        from raccolta import richiesta_app_store
        import contextlib, io
        from unittest import mock
        http, _, _ = api_finta(richieste=[])
        amb = {"ASC_KEY_ID": "K", "ASC_ISSUER_ID": "I", "ASC_PRIVATE_KEY": "P"}
        with mock.patch.object(asc, "token", return_value="J"), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(richiesta_app_store.main(amb, http=http), 0)
        self.assertIn("R9", out.getvalue())
        self.assertIn("revoca la chiave Admin", out.getvalue())


if __name__ == "__main__":
    unittest.main()
