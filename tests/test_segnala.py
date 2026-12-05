import unittest

from raccolta import segnala


class Azioni(unittest.TestCase):
    def test_apre_commenta_chiude(self):
        esito = {"google": "errore: HTTP 403", "instagram": "errore: token scaduto", "facebook": "ok: 2 file", "cloudflare": "saltata: mancano i segreti"}
        aperte = {"instagram": 12, "facebook": 9}
        a = segnala.azioni(esito, aperte)
        self.assertIn(("apri", "google", "La raccolta da google non è riuscita:\n\n```\nerrore: HTTP 403\n```"), a)
        self.assertIn(("commenta", 12, "Ancora in errore:\n\n```\nerrore: token scaduto\n```"), a)
        self.assertIn(("chiudi", 9, "Di nuovo a posto: ok: 2 file"), a)
        self.assertEqual(len(a), 3)

    def test_titolo(self):
        self.assertEqual(segnala.titolo("google"), "raccolta: google non risponde")
