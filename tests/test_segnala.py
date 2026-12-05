import unittest

from raccolta import segnala


class Azioni(unittest.TestCase):
    def test_apre_commenta_chiude(self):
        esito = {"google": "errore: HTTP 403", "instagram": "errore: token scaduto", "facebook": "ok", "cloudflare": "saltata: mancano i segreti"}
        aperte = {"instagram": 12, "facebook": 9}
        a = segnala.azioni(esito, aperte)
        self.assertIn(("apri", "google", "La raccolta da google non è riuscita:\n\n~~~~\nerrore: HTTP 403\n~~~~"), a)
        self.assertIn(("commenta", 12, "Ancora in errore:\n\n~~~~\nerrore: token scaduto\n~~~~"), a)
        self.assertIn(("chiudi", 9, "Di nuovo a posto: ok"), a)
        self.assertEqual(len(a), 3)

    def test_backtick_e_tilde_non_rompono_il_riquadro(self):
        a = segnala.azioni({"google": "errore: ```rotto``` e ~~~~ anche"}, {})
        corpo = a[0][2]
        self.assertTrue(corpo.endswith("\n~~~~"))
        dentro = corpo.split("~~~~\n", 1)[1][:-len("\n~~~~")]
        self.assertNotIn("~~~~", dentro)
        self.assertIn("```rotto```", dentro)

    def test_titolo(self):
        self.assertEqual(segnala.titolo("google"), "raccolta: google non risponde")

    def test_esito_mancante_e_un_errore_della_raccolta(self):
        esito = segnala.leggi("/percorso/che/non/esiste.json")
        self.assertEqual(list(esito), ["raccolta"])
        self.assertTrue(esito["raccolta"].startswith("errore"))

    def test_esito_presente_chiude_la_issue_della_raccolta(self):
        import tempfile, json as j
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            j.dump({"giorno": "2026-12-06", "fonti": {"google": "ok"}}, f)
        esito = segnala.leggi(f.name)
        self.assertEqual(esito, {"google": "ok", "raccolta": "ok"})
        self.assertEqual(segnala.azioni(esito, {"raccolta": 7}), [("chiudi", 7, "Di nuovo a posto: ok")])
