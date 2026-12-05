import datetime as dt
import json
import os
import tempfile
import unittest
from unittest import mock

from raccolta import comune


class Date(unittest.TestCase):
    def test_oggi_roma_dopo_mezzanotte_italiana(self):
        # 23:30 UTC del 4/12 è già il 5/12 a Torino
        adesso = dt.datetime(2026, 12, 4, 23, 30, tzinfo=dt.timezone.utc)
        self.assertEqual(comune.oggi_roma(adesso), dt.date(2026, 12, 5))

    def test_giorni(self):
        self.assertEqual(comune.giorni(dt.date(2026, 12, 1), dt.date(2026, 12, 3)),
                         [dt.date(2026, 12, 1), dt.date(2026, 12, 2), dt.date(2026, 12, 3)])
        self.assertEqual(comune.giorni(dt.date(2026, 12, 3), dt.date(2026, 12, 1)), [])


class File(unittest.TestCase):
    def test_scrivi_json_dice_se_cambia(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a", "b.json")
            self.assertTrue(comune.scrivi_json(p, {"b": 1, "a": "è"}))
            self.assertFalse(comune.scrivi_json(p, {"a": "è", "b": 1}))
            self.assertEqual(comune.leggi_json(p), {"a": "è", "b": 1})
            self.assertIsNone(comune.leggi_json(os.path.join(d, "no.json")))


class Http(unittest.TestCase):
    def test_errore_senza_parametri_nell_url(self):
        import urllib.error
        errore = urllib.error.HTTPError("https://x.test/a?access_token=SEGRETO", 400, "bad", {}, None)
        errore.read = lambda: b'{"error":{"message":"no"}}'
        with mock.patch("urllib.request.urlopen", side_effect=errore):
            with self.assertRaises(comune.ErroreFonte) as c:
                comune.http_json("https://x.test/a?access_token=SEGRETO")
        self.assertNotIn("SEGRETO", str(c.exception))
        self.assertIn("HTTP 400", str(c.exception))

    def test_user_agent_e_json(self):
        visto = {}

        class Risposta:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b'{"ok": true}'

        def apri(req, timeout):
            visto["ua"] = req.get_header("User-agent")
            visto["corpo"] = req.data
            return Risposta()

        with mock.patch("urllib.request.urlopen", side_effect=apri):
            self.assertEqual(comune.http_json("https://x.test", metodo="POST", dati={"a": 1}), {"ok": True})
        self.assertIn("unofficial", visto["ua"])
        self.assertEqual(json.loads(visto["corpo"]), {"a": 1})
