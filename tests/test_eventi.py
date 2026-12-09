import json
import os
import re
import shutil
import subprocess
import unittest

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGINA = os.path.join(RADICE, "docs", "eventi.html")


def leggi(*parti):
    with open(os.path.join(RADICE, *parti), encoding="utf-8") as f:
        return f.read()


class PaginaEventi(unittest.TestCase):
    """La pagina «Eventi in città» (docs/eventi.html): statica, senza script esterni."""

    def setUp(self):
        self.html = leggi("docs", "eventi.html")

    def test_esiste_ed_e_in_italiano(self):
        self.assertIn('<html lang="it">', self.html)
        self.assertIn("<h1>Eventi in città</h1>", self.html)

    def test_legge_l_elenco_del_sito(self):
        self.assertIn('"https://arriva-to.it/consigli/pannello.json"', self.html)
        self.assertIn("Non riesco a leggere l'elenco dal sito. Riprova più tardi.", self.html)

    def test_carica_lo_script_e_nessuno_script_esterno(self):
        sorgenti = re.findall(r"<script[^>]*\ssrc=\"([^\"]*)\"", self.html)
        self.assertEqual(sorgenti, ["eventi.js"])
        self.assertTrue(os.path.exists(os.path.join(RADICE, "docs", "eventi.js")))
        # Niente fogli di stile o caratteri da altri siti, niente cookie.
        self.assertNotRegex(self.html, r"<link[^>]+href=\"https?://")
        self.assertNotIn("document.cookie", self.html)

    def test_niente_innerhtml(self):
        # I testi dell'elenco sono dati: la pagina li mette nel DOM solo come testo.
        for nome, testo in (("eventi.html", self.html), ("eventi.js", leggi("docs", "eventi.js"))):
            for vietato in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
                self.assertFalse(vietato in testo, f"{vietato} in {nome}")

    def test_la_pagina_non_e_collegata_ne_indicizzata(self):
        # Scelta della proprietaria (9/12/2026): la pagina resta pubblica ma non si mostra in giro.
        self.assertIn('<meta name="robots" content="noindex">', self.html)
        for percorso in (("analisi", "cruscotto.html"), ("docs", "index.html")):
            self.assertNotIn("eventi.html", leggi(*percorso), percorso)


@unittest.skipUnless(shutil.which("node"), "node non c'è: i test di docs/eventi.test.mjs girano nel workflow")
class LogicaEventi(unittest.TestCase):
    """Con node a disposizione, controlla i link e il gruppo «Finiti» sull'elenco di esempio."""

    def esegui(self, codice):
        r = subprocess.run(["node", "-e", codice], cwd=RADICE, capture_output=True, text=True, check=True,
                           env={**os.environ, "TZ": "America/New_York"})
        return json.loads(r.stdout)

    def test_link_e_finiti_sull_esempio(self):
        out = self.esegui(
            "const E=require('./docs/eventi.js');"
            "const d=require('./tests/pannello-esempio.json');"
            "const g=E.raggruppa(d.eventi,new Date('2026-12-09T18:00:00+01:00'));"
            "const u=new URL(E.urlIssue('togli',d.eventi[1]));"
            "console.log(JSON.stringify({in:g.inCorso.map(e=>e.id),fin:g.finiti.map(e=>e.id),"
            "base:u.origin+u.pathname,label:u.searchParams.get('labels'),body:u.searchParams.get('body')}))")
        self.assertEqual(out["fin"], ["mercatino-sant-ambrogio-2026"])
        self.assertEqual(len(out["in"]), 3)
        self.assertEqual(out["base"], "https://github.com/flbanca/arrivato-app/issues/new")
        self.assertEqual(out["label"], "pannello")
        self.assertEqual(out["body"], "pannello: togli\nid: apertura-biblioteca-centrale-11-dicembre-2026\n\n"
                                      "Togli dall'app: Apertura della nuova Biblioteca Centrale, 11-13 dicembre 2026.")


if __name__ == "__main__":
    unittest.main()
