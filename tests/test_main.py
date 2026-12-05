import datetime as dt
import json
import os
import tempfile
import unittest
from unittest import mock

from raccolta import __main__ as principale

ADESSO = dt.datetime(2026, 12, 5, 6, 0, tzinfo=dt.timezone.utc)  # 07:00 a Torino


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
            esito = principale.esegui([], amb, adesso=ADESSO, radice=r)
        self.assertEqual(visto["google"], ("2026-11-30", "2026-12-04"))  # ultimi 5 giorni, fino a ieri
        self.assertEqual(esito["google"], "ok: 1 file")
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
            principale.esegui(["--da", "2026-11-22"], amb, adesso=ADESSO, radice=r)
        self.assertEqual(visto["primo"], "2026-11-22")

    def test_errore_di_rete_grezzo_non_ferma_le_altre(self):
        amb = {"GSC_SERVICE_ACCOUNT": json.dumps({"client_email": "a", "private_key": "k"}), "CF_API_TOKEN": "t", "CF_ACCOUNT_ID": "a"}
        with tempfile.TemporaryDirectory() as r, \
                mock.patch.object(principale.google_auth, "token_accesso", return_value="T"), \
                mock.patch.object(principale.search_console, "raccogli", side_effect=ConnectionResetError("reset")), \
                mock.patch.object(principale.cloudflare, "raccogli", return_value=["a", "b"]) as cf:
            esito = principale.esegui([], amb, adesso=ADESSO, radice=r)
        self.assertEqual(esito["google"], "errore: ConnectionResetError: reset")
        self.assertEqual(esito["cloudflare"], "ok: 2 file")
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
