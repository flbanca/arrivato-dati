import datetime as dt
import json
import os
import tempfile
import unittest
from unittest import mock

from raccolta import __main__ as principale
from raccolta.comune import scrivi_json

ADESSO = dt.datetime(2026, 12, 5, 6, 0, tzinfo=dt.timezone.utc)  # 07:00 a Torino


def setUpModule():
    # Google Play usa lo stesso segreto di Search Console: nei test non deve mai andare in rete.
    finto = mock.patch.object(principale.google_play, "raccogli", return_value=[])
    finto.start()
    unittest.addModuleCleanup(finto.stop)


class Esegui(unittest.TestCase):
    def test_senza_segreti_tutto_saltato(self):
        with tempfile.TemporaryDirectory() as r:
            esito = principale.esegui([], {}, adesso=ADESSO, radice=r)
            self.assertEqual(set(esito.values()), {"saltata: mancano i segreti"})
            with open(os.path.join(r, "esito.json")) as f:
                self.assertEqual(json.load(f)["fonti"], esito)

    def test_intervalli_e_isolamento_degli_errori(self):
        visto = {}

        def sc_raccogli(giorni, token, cartella, http):
            visto["google"] = (giorni[0].isoformat(), giorni[-1].isoformat())
            return ["x"]

        def cf_raccogli(giorni, account, token, cartella, http):
            raise principale.ErroreFonte("HTTP 403")

        amb = {"GSC_SERVICE_ACCOUNT": json.dumps({"client_email": "a", "private_key": "k"}), "CF_API_TOKEN": "t", "CF_ACCOUNT_ID": "a"}
        with tempfile.TemporaryDirectory() as r, \
                mock.patch.object(principale.google_auth, "token_accesso", return_value="T"), \
                mock.patch.object(principale.search_console, "raccogli", side_effect=sc_raccogli), \
                mock.patch.object(principale.cloudflare, "raccogli", side_effect=cf_raccogli):
            scrivi_json(f"{r}/search-console/2026-12-01.json", {"data": "2026-12-01", "siti": {}})
            esito = principale.esegui([], amb, adesso=ADESSO, radice=r)
        self.assertEqual(visto["google"], ("2026-11-30", "2026-12-04"))  # ultimi 5 giorni, fino a ieri
        self.assertEqual(esito["google"], "ok")
        self.assertTrue(esito["cloudflare"].startswith("errore: HTTP 403"))
        self.assertEqual(esito["instagram"], "saltata: mancano i segreti")

    def test_storico_con_da(self):
        visto = {}

        def sc_raccogli(giorni, token, cartella, http):
            visto["primo"] = giorni[0].isoformat()
            return []

        amb = {"GSC_SERVICE_ACCOUNT": json.dumps({"client_email": "a", "private_key": "k"})}
        with tempfile.TemporaryDirectory() as r, \
                mock.patch.object(principale.google_auth, "token_accesso", return_value="T"), \
                mock.patch.object(principale.search_console, "raccogli", side_effect=sc_raccogli):
            scrivi_json(f"{r}/search-console/2026-12-01.json", {"data": "2026-12-01", "siti": {}})
            principale.esegui(["--da", "2026-11-25"], amb, adesso=ADESSO, radice=r)
        self.assertEqual(visto["primo"], "2026-11-25")

    def test_errore_di_rete_grezzo_non_ferma_le_altre(self):
        amb = {"GSC_SERVICE_ACCOUNT": json.dumps({"client_email": "a", "private_key": "k"}), "CF_API_TOKEN": "t", "CF_ACCOUNT_ID": "a"}
        with tempfile.TemporaryDirectory() as r, \
                mock.patch.object(principale.google_auth, "token_accesso", return_value="T"), \
                mock.patch.object(principale.search_console, "raccogli", side_effect=ConnectionResetError("reset")), \
                mock.patch.object(principale.cloudflare, "raccogli", return_value=["a", "b"]) as cf:
            esito = principale.esegui([], amb, adesso=ADESSO, radice=r)
        self.assertEqual(esito["google"], "errore: ConnectionResetError: reset")
        self.assertEqual(esito["cloudflare"], "ok")
        cf.assert_called_once()

    def test_i_segreti_non_finiscono_nell_esito(self):
        segreto = "SEGRETO-DEL-TOKEN-123"
        amb = {"META_INSIGHTS_TOKEN": segreto, "GSC_SERVICE_ACCOUNT": "{non json " + segreto}
        with tempfile.TemporaryDirectory() as r, \
                mock.patch.object(principale.meta, "raccogli_instagram", side_effect=ValueError(f"url con {segreto}")), \
                mock.patch.object(principale.meta, "raccogli_facebook", return_value=[]):
            esito = principale.esegui([], amb, adesso=ADESSO, radice=r)
            with open(os.path.join(r, "esito.json")) as f:
                contenuto = f.read()
        self.assertNotIn(segreto, contenuto)
        self.assertTrue(esito["google"].startswith("errore:"))
        self.assertTrue(esito["instagram"].startswith("errore:"))


AMB_TUTTI = {"GSC_SERVICE_ACCOUNT": json.dumps({"client_email": "a", "private_key": "k"}), "CF_API_TOKEN": "t",
             "CF_ACCOUNT_ID": "a", "META_INSIGHTS_TOKEN": "m", "ASC_KEY_ID": "K", "ASC_ISSUER_ID": "I", "ASC_VENDOR_NUMBER": "85000000",
             "ASC_PRIVATE_KEY": "-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----\n"}


class GooglePlay(unittest.TestCase):
    def test_token_con_lo_scope_di_cloud_storage(self):
        visto = {}

        def token(credenziali, scope, http):
            visto["scope"] = scope
            return "T"

        def raccogli(t, cartella, oggi, http):
            visto["chiamata"] = (t, os.path.basename(cartella), oggi.isoformat())
            return ["installazioni/2026-12-04"]

        amb = {"GSC_SERVICE_ACCOUNT": json.dumps({"client_email": "a", "private_key": "k"})}
        with tempfile.TemporaryDirectory() as r, \
                mock.patch.object(principale.google_auth, "token_accesso", side_effect=token), \
                mock.patch.object(principale.search_console, "raccogli", return_value=[]), \
                mock.patch.object(principale.google_play, "raccogli", side_effect=raccogli):
            esito = principale.esegui([], amb, adesso=ADESSO, radice=r)
        self.assertEqual(esito["google-play"], "ok")
        self.assertEqual(visto["scope"], "https://www.googleapis.com/auth/devstorage.read_only")
        self.assertEqual(visto["chiamata"], ("T", "google-play", "2026-12-05"))


class Finestre(unittest.TestCase):
    """Prima raccolta: ogni fonte con la cartella vuota riprende lo storico da sola."""

    def finestre(self, argv=(), prepara=None):
        visto = {}

        def sc(giorni, token, cartella, http):
            visto["google"] = (giorni[0].isoformat(), giorni[-1].isoformat())
            return []

        def cf(giorni, account, token, cartella, http):
            visto["cloudflare"] = (giorni[0].isoformat(), giorni[-1].isoformat())
            return []

        def ig(utente, token, oggi, cartella, http, vita):
            visto["instagram"] = vita
            return []

        def fb(pagina, token, oggi, cartella, http, vita):
            visto["facebook"] = vita
            return []

        with tempfile.TemporaryDirectory() as r, \
                mock.patch.object(principale.google_auth, "token_accesso", return_value="T"), \
                mock.patch.object(principale.search_console, "raccogli", side_effect=sc), \
                mock.patch.object(principale.cloudflare, "raccogli", side_effect=cf), \
                mock.patch.object(principale.meta, "raccogli_instagram", side_effect=ig), \
                mock.patch.object(principale.meta, "raccogli_facebook", side_effect=fb), \
                mock.patch.object(principale.app_store, "token", return_value="J"), \
                mock.patch.object(principale.app_store, "raccogli", return_value=[]), \
                mock.patch.object(principale.vendite, "raccogli", return_value=[]), \
                mock.patch.object(principale.inserzioni, "raccogli", return_value=[]):
            if prepara:
                prepara(r)
            esito = principale.esegui(list(argv), AMB_TUTTI, adesso=ADESSO, radice=r)
        self.assertEqual(set(esito.values()), {"ok"})
        return visto

    def test_cartelle_vuote_storico_completo(self):
        v = self.finestre()
        self.assertEqual(v["google"], ("2026-11-22", "2026-12-04"))
        self.assertEqual(v["cloudflare"], ("2026-12-04", "2026-12-04"))
        self.assertGreaterEqual(v["instagram"], 10000)
        self.assertGreaterEqual(v["facebook"], 10000)

    def test_cartelle_piene_finestre_normali(self):
        def prepara(r):
            scrivi_json(f"{r}/search-console/2026-12-01.json", {"data": "2026-12-01", "siti": {}})
            scrivi_json(f"{r}/cloudflare/2026-12-04.json", {"data": "2026-12-04", "righe": []})
            scrivi_json(f"{r}/instagram/111.json", {"media_id": "111"})
            scrivi_json(f"{r}/facebook/999_222.json", {"post_id": "999_222"})

        v = self.finestre(prepara=prepara)
        self.assertEqual(v["google"], ("2026-11-30", "2026-12-04"))
        self.assertEqual(v["cloudflare"], ("2026-12-03", "2026-12-04"))
        self.assertEqual(v["instagram"], 30)
        self.assertEqual(v["facebook"], 30)

    def test_solo_account_instagram_non_basta(self):
        # I totali del profilo non sono post: senza post si riprende tutto lo storico.
        v = self.finestre(prepara=lambda r: scrivi_json(f"{r}/instagram/account/2026-12-04.json", {"data": "2026-12-04"}))
        self.assertGreaterEqual(v["instagram"], 10000)

    def test_da_troppo_presto_viene_limitato(self):
        def prepara(r):
            scrivi_json(f"{r}/instagram/111.json", {"media_id": "111"})
            scrivi_json(f"{r}/facebook/999_222.json", {"post_id": "999_222"})

        v = self.finestre(["--da", "2026-10-01"], prepara)
        self.assertEqual(v["google"], ("2026-11-22", "2026-12-04"))
        self.assertEqual(v["cloudflare"], ("2026-12-04", "2026-12-04"))
        self.assertEqual(v["instagram"], 30)  # Meta non dipende da --da
        self.assertEqual(v["facebook"], 30)

    def test_da_dopo_l_inizio_vale_anche_con_cartelle_piene(self):
        def prepara(r):
            scrivi_json(f"{r}/search-console/2026-12-01.json", {"data": "2026-12-01", "siti": {}})
            scrivi_json(f"{r}/cloudflare/2026-12-04.json", {"data": "2026-12-04", "righe": []})

        v = self.finestre(["--da", "2026-11-25"], prepara)
        self.assertEqual(v["google"], ("2026-11-25", "2026-12-04"))
        self.assertEqual(v["cloudflare"], ("2026-12-04", "2026-12-04"))


class Redazione(unittest.TestCase):
    def setUp(self):
        principale.SEGRETI_TROVATI.clear()

    def test_chiave_privata_e_token_google_mascherati(self):
        chiave = "-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASC\nqwertyuiopasdfgh\n-----END PRIVATE KEY-----\n"
        credenziali = {"client_email": "raccolta@x.iam.gserviceaccount.com", "private_key": chiave,
                       "private_key_id": "abcdef0123456789abcdef"}
        token = "ya29.TOKEN-DI-ACCESSO-GOOGLE"

        def sc(giorni, t, cartella, http):
            raise principale.ErroreFonte(
                f"chiave {chiave} id {credenziali['private_key_id']} escape {chiave.replace(chr(10), chr(92) + 'n')} token {t}")

        amb = {"GSC_SERVICE_ACCOUNT": json.dumps(credenziali)}
        with tempfile.TemporaryDirectory() as r, \
                mock.patch.object(principale.google_auth, "token_accesso", return_value=token), \
                mock.patch.object(principale.search_console, "raccogli", side_effect=sc):
            esito = principale.esegui([], amb, adesso=ADESSO, radice=r)
        msg = esito["google"]
        self.assertTrue(msg.startswith("errore: chiave ***"), msg)
        for pezzo in ("MIIEvQIBADANBgkqhkiG9w0BAQEFAASC", "qwertyuiopasdfgh", "abcdef0123456789abcdef", token):
            self.assertNotIn(pezzo, msg)
        self.assertIn("token ***", msg)
        self.assertIn("id ***", msg)

    def test_token_e_chiave_app_store_mascherati(self):
        chiave = "-----BEGIN PRIVATE KEY-----\nMIGTAgEAMBMGByqGSM49AgEGCCqGSM49\n-----END PRIVATE KEY-----\n"
        token = "eyJhbGciOiJFUzI1NiJ9.CORPO.FIRMA"

        def raccogli(app, t, cartella, http, oggi=None):
            raise principale.ErroreFonte(f"token {t} chiave {chiave}")

        amb = {"ASC_KEY_ID": "KEYID12345", "ASC_ISSUER_ID": "issuer-uuid-1234", "ASC_PRIVATE_KEY": chiave}
        with tempfile.TemporaryDirectory() as r, \
                mock.patch.object(principale.app_store, "token", return_value=token), \
                mock.patch.object(principale.app_store, "raccogli", side_effect=raccogli):
            esito = principale.esegui([], amb, adesso=ADESSO, radice=r)
        msg = esito["app-store"]
        self.assertTrue(msg.startswith("errore: token ***"), msg)
        for pezzo in (token, "MIGTAgEAMBMGByqGSM49AgEGCCqGSM49"):
            self.assertNotIn(pezzo, msg)

    def test_esito_vecchio_cancellato_se_la_raccolta_si_ferma(self):
        with tempfile.TemporaryDirectory() as r, \
                mock.patch.object(principale.conteggi, "scrivi", side_effect=RuntimeError("rotto")):
            scrivi_json(f"{r}/esito.json", {"giorno": "2026-12-04", "fonti": {"google": "ok"}})
            with self.assertRaises(RuntimeError):
                principale.esegui([], {}, adesso=ADESSO, radice=r)
            self.assertFalse(os.path.exists(f"{r}/esito.json"))
