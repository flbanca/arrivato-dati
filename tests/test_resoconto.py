import datetime as dt
import json
import os
import tempfile
import unittest

from analisi import azioni, resoconto

D = dt.date
SOGLIE = {"impressioni_min_28g": 100, "ctr_basso": 0.02, "posizione_da": 8, "posizione_a": 20,
          "query_min_28g": 20, "post_finestra_giorni": 28, "post_eta_giorni": 7}


def scrivi(percorso, dati):
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    with open(percorso, "w") as f:
        json.dump(dati, f)


class Azioni(unittest.TestCase):
    def test_da_verificare(self):
        a = [{"id": "1", "stato": "aperta", "verifica": "2026-12-07"},
             {"id": "2", "stato": "aperta", "verifica": "2026-12-20"},
             {"id": "3", "stato": "riuscita", "verifica": "2026-12-01"}]
        self.assertEqual([x["id"] for x in azioni.da_verificare(a, D(2026, 12, 7))], ["1"])
        self.assertEqual([x["id"] for x in azioni.aperte(a)], ["1", "2"])


class Numeri(unittest.TestCase):
    def setUp(self):
        self.dati = tempfile.mkdtemp()
        # Google: 28/11 (finestra della S49) e 21/11 (settimana prima)
        for giorno, imp, clic in (("2026-11-28", 30, 1), ("2026-11-21", 10, 0)):
            scrivi(f"{self.dati}/search-console/{giorno}.json", {"data": giorno, "siti": {"https://arriva-to.it/": {
                "pagine": [{"page": "https://arriva-to.it/come-arrivare/inalpi-arena.html", "impressioni": imp, "clic": clic,
                            "ctr": clic / imp, "posizione": 6.0}],
                "dettaglio": [{"query": "inalpi arena come arrivare", "page": "https://arriva-to.it/come-arrivare/inalpi-arena.html",
                               "country": "ita", "device": "MOBILE", "impressioni": imp, "clic": clic, "ctr": clic / imp, "posizione": 6.0}]}}})
        scrivi(f"{self.dati}/cloudflare/2026-12-04.json", {"data": "2026-12-04", "righe": [
            {"percorso": "/", "provenienza": "l.instagram.com", "dispositivo": "mobile", "paese": "IT", "visite": 5, "pagine_viste": 6}]})
        scrivi(f"{self.dati}/instagram/1.json", {"media_id": "1", "coda": "2026-12-02-weekend", "tipo": "CAROUSEL_ALBUM",
                                                 "permalink": "https://www.instagram.com/p/x/", "pubblicato": "2026-12-02T10:00:00+0000",
                                                 "misure": {"2026-12-05": {"reach": 120, "saved": 4, "shares": 2, "views": 300}}})
        scrivi(f"{self.dati}/instagram/account/2026-12-04.json", {"data": "2026-12-04", "reach": 580, "profile_views": 18,
                                                                 "website_clicks": 1, "follower_alla_raccolta": 35})
        self.coda = [{"id": "2026-12-09-cremonini", "publish_at": "2026-12-09T18:00:00+01:00", "check_before": ["orari"],
                      "status": "scheduled"}]
        self.azioni = [{"id": "2026-S48-1", "aperta": "2026-11-23", "cosa": "Titolo Inalpi", "atteso": "CTR 2%",
                        "misura": "ctr", "verifica": "2026-12-07", "stato": "aperta", "esito": ""}]

    def test_numeri_contenuto(self):
        md, riga = resoconto.numeri("2026-S49", self.dati, self.coda, self.azioni, SOGLIE)
        self.assertIn("# Numeri della settimana 2026-S49 (30/11–6/12)", md)
        self.assertIn("Google (28/11–4/12)", md)
        self.assertIn("2026-12-02-weekend", md)
        self.assertIn("2026-12-09-cremonini", md)   # da approvare nella settimana dopo
        self.assertIn("2026-S48-1", md)             # azione da verificare
        self.assertIn("l.instagram.com", md)
        self.assertIn("Assistenti AI: nessuna visita.", md)
        self.assertNotIn("None", md)
        self.assertEqual(riga, {"settimana": "2026-S49", "google_impressioni": 30, "google_clic": 1, "google_giorni": 1,
                                "sito_visite": 5, "sito_pagine_viste": 6, "sito_giorni": 1,
                                "ig_copertura_somma": 580, "ig_visite_profilo": 18, "ig_tocchi_link": 1, "ig_follower": 35,
                                "ig_giorni": 1, "post_pubblicati": 1})

    def test_candidata_ricerca_senza_guida_mostra_la_ricerca(self):
        scrivi(f"{self.dati}/search-console/2026-12-01.json", {"data": "2026-12-01", "siti": {"https://arriva-to.it/": {
            "pagine": [{"page": "https://arriva-to.it/", "impressioni": 25, "clic": 0, "ctr": 0.0, "posizione": 7.0}],
            "dettaglio": [{"query": "arrivi gtt", "page": "https://arriva-to.it/", "country": "ita", "device": "MOBILE",
                           "impressioni": 25, "clic": 0, "ctr": 0.0, "posizione": 7.0}]}}})
        md, _ = resoconto.numeri("2026-S49", self.dati, None, [], SOGLIE)
        self.assertIn("query_senza_guida: «arrivi gtt» → /", md)

    def test_numeri_deterministici_e_senza_coda(self):
        a, _ = resoconto.numeri("2026-S49", self.dati, None, [], SOGLIE)
        b, _ = resoconto.numeri("2026-S49", self.dati, None, [], SOGLIE)
        self.assertEqual(a, b)
        self.assertIn("coda dei post non leggibile", a)

    def test_pubblico_senza_query_e_sostituisce_la_settimana(self):
        dir_ = tempfile.mkdtemp()
        p = os.path.join(dir_, "pubblico", "settimane.csv")
        _, riga = resoconto.numeri("2026-S49", self.dati, None, [], SOGLIE)
        self.assertTrue(resoconto.aggiorna_pubblico(p, riga))
        self.assertFalse(resoconto.aggiorna_pubblico(p, riga))   # nessun cambiamento, nessuna scrittura
        riga2 = dict(riga, sito_visite=9)
        self.assertTrue(resoconto.aggiorna_pubblico(p, riga2))
        testo = open(p).read()
        self.assertEqual(testo.count("2026-S49"), 1)
        self.assertNotIn("inalpi arena come arrivare", testo)
        self.assertTrue(testo.startswith(",".join(resoconto.CAMPI_PUBBLICI)))


class Formato(unittest.TestCase):
    def test_num_senza_decimali_inutili(self):
        self.assertEqual(resoconto._num(95.0), "95")
        self.assertEqual(resoconto._num(95.5), "95,5")
        self.assertEqual(resoconto._num(7), "7")
        self.assertEqual(resoconto._num(None), "n.d.")
        self.assertEqual(resoconto._num(3.14159, 1), "3,1")


class Cli(unittest.TestCase):
    def test_main_scrive_solo_se_cambia(self):
        from analisi import __main__ as m
        radice = tempfile.mkdtemp()
        os.makedirs(f"{radice}/dati")
        chiamate = []

        def http(url, **_):
            chiamate.append(url)
            return {"posts": []}

        argv = ["--radice", radice, "--settimana", "2026-S49"]
        self.assertEqual(m.main(argv, http=http), 0)
        self.assertTrue(os.path.exists(f"{radice}/resoconti/2026-S49-numeri.md"))
        self.assertTrue(os.path.exists(f"{radice}/pubblico/settimane.csv"))
        prima = os.path.getmtime(f"{radice}/resoconti/2026-S49-numeri.md")
        self.assertEqual(m.main(argv, http=http), 0)
        self.assertEqual(os.path.getmtime(f"{radice}/resoconti/2026-S49-numeri.md"), prima)

    def test_main_coda_in_errore_non_ferma(self):
        from analisi import __main__ as m
        from raccolta.comune import ErroreFonte
        radice = tempfile.mkdtemp()

        def http(url, **_):
            raise ErroreFonte("GET x: HTTP 500")

        self.assertEqual(m.main(["--radice", radice, "--settimana", "2026-S49"], http=http), 0)
        self.assertIn("coda dei post non leggibile", open(f"{radice}/resoconti/2026-S49-numeri.md").read())

    def test_settimana_di_default(self):
        from analisi import __main__ as m
        self.assertEqual(m.settimana_di_default(D(2026, 12, 7)), "2026-S49")


def _sc(dati, giorno, imp, clic=0):
    scrivi(f"{dati}/search-console/{giorno}.json", {"data": giorno, "siti": {"https://arriva-to.it/": {
        "pagine": [{"page": "https://arriva-to.it/", "impressioni": imp, "clic": clic, "ctr": clic / imp, "posizione": 5.0}],
        "dettaglio": []}}})


def _riga_tabella(md, etichetta):
    return next(r for r in md.splitlines() if r.startswith(f"| {etichetta} |"))


class Variazione(unittest.TestCase):
    def test_percentuale_solo_con_almeno_5_giorni_per_parte(self):
        self.assertEqual(resoconto.variazione(120, 100, 7, 5), "+20%")
        self.assertEqual(resoconto.variazione(120, 100, 7, 1), "n.d. (dati per 1 giorno)")
        self.assertEqual(resoconto.variazione(120, 100, 4, 7), "n.d. (dati per 4 giorni)")
        self.assertEqual(resoconto.variazione(120, 0, 7, 7), "n.d.")


class DatiMancanti(unittest.TestCase):
    """Come i dati veri: Google ha un solo giorno nella settimana prima, sito e account niente."""

    def setUp(self):
        self.dati = tempfile.mkdtemp()
        _sc(self.dati, "2026-11-22", 10)                       # S49: settimana prima (21-27/11), 1 giorno
        for i in range(7):                                      # S49: finestra 28/11-4/12, 7 giorni
            _sc(self.dati, (D(2026, 11, 28) + dt.timedelta(days=i)).isoformat(), 20, 1)

    def test_google_niente_percentuale_contro_un_giorno(self):
        md, _ = resoconto.numeri("2026-S49", self.dati, [], [], SOGLIE)
        riga = _riga_tabella(md, "Impressioni")
        self.assertIn("n.d. (dati per 1 giorno)", riga)
        self.assertNotIn("%", riga)

    def test_senza_giorni_non_e_zero(self):
        md, riga = resoconto.numeri("2026-S49", self.dati, [], [], SOGLIE)
        self.assertEqual(_riga_tabella(md, "Visite"), "| Visite | n.d. | n.d. | n.d. (dati per 0 giorni) |")
        self.assertEqual(_riga_tabella(md, "Visite al profilo"),
                         "| Visite al profilo | n.d. | n.d. | n.d. (dati per 0 giorni) |")
        for campo in ("sito_visite", "sito_pagine_viste", "ig_copertura_somma", "ig_visite_profilo", "ig_tocchi_link"):
            self.assertIsNone(riga[campo], campo)
        self.assertEqual((riga["sito_giorni"], riga["ig_giorni"], riga["google_giorni"]), (0, 0, 7))
        self.assertEqual(riga["google_impressioni"], 140)

    def test_google_senza_giorni_non_e_zero(self):
        md, riga = resoconto.numeri("2026-S47", self.dati, [], [], SOGLIE)   # finestra 14-20/11: nessun file
        self.assertTrue(_riga_tabella(md, "Impressioni").startswith("| Impressioni | n.d. | n.d. |"))
        self.assertIsNone(riga["google_impressioni"])
        self.assertIsNone(riga["google_clic"])
        self.assertEqual(riga["google_giorni"], 0)

    def test_csv_vuoto_per_i_dati_mancanti_e_zero_per_i_giorni(self):
        _, riga = resoconto.numeri("2026-S49", self.dati, [], [], SOGLIE)
        p = os.path.join(tempfile.mkdtemp(), "pubblico", "settimane.csv")
        resoconto.aggiorna_pubblico(p, riga)
        import csv
        r = next(csv.DictReader(open(p)))
        self.assertEqual(r["sito_visite"], "")
        self.assertEqual(r["ig_copertura_somma"], "")
        self.assertEqual(r["sito_giorni"], "0")
        self.assertEqual(r["ig_giorni"], "0")

    def test_media_4_settimane_divide_per_le_settimane_con_dati(self):
        # S50: finestra 5-11/12; le 4 settimane prima sono 7/11-4/12. Dati in due di esse: 21-27/11 (10) e 28/11-4/12 (140).
        md, _ = resoconto.numeri("2026-S50", self.dati, [], [], SOGLIE)
        self.assertIn("| 75,0 (2 settimane) |", _riga_tabella(md, "Impressioni"))
        md, _ = resoconto.numeri("2026-S47", self.dati, [], [], SOGLIE)
        self.assertTrue(_riga_tabella(md, "Impressioni").endswith("| n.d. |"))


class PostGiovani(unittest.TestCase):
    def setUp(self):
        self.dati = tempfile.mkdtemp()
        # S49 = 30/11-6/12. Post del 5/12 misurato il 6/12 (1 giorno): provvisorio.
        scrivi(f"{self.dati}/instagram/1.json", {"media_id": "1", "coda": "giovane", "tipo": "FEED", "permalink": "p1",
                                                 "pubblicato": "2026-12-05T10:00:00+0000",
                                                 "misure": {"2026-12-06": {"reach": 40, "views": 50, "saved": 0, "shares": 0}}})
        # S48 = 23-29/11. Post del 24/11, misure a 3 e a 8 giorni.
        scrivi(f"{self.dati}/instagram/2.json", {"media_id": "2", "coda": "maturo", "tipo": "FEED", "permalink": "p2",
                                                 "pubblicato": "2026-11-24T10:00:00+0000",
                                                 "misure": {"2026-11-27": {"reach": 10, "views": 20, "saved": 0, "shares": 0},
                                                            "2026-12-02": {"reach": 90, "views": 150, "saved": 3, "shares": 1}}})

    def test_post_giovane_provvisorio_e_settimana_prima_a_7_giorni(self):
        md, _ = resoconto.numeri("2026-S49", self.dati, [], [], SOGLIE)
        settimana, prima = md.split("### Post della settimana prima (misure a 7 giorni)")
        riga = next(r for r in settimana.splitlines() if "giovane" in r)
        self.assertIn("provvisorio", riga)
        self.assertNotIn("mediana", riga)
        riga = next(r for r in prima.splitlines() if "maturo" in r)
        self.assertIn("| 8 |", riga)
        self.assertIn("90 (mediana 90)", riga)   # la mediana conta solo le misure a 7 giorni, non il post giovane
        self.assertNotIn("provvisorio", riga)


class AzioniMalformate(unittest.TestCase):
    VOCI = [{"id": "ok", "stato": "aperta", "verifica": "2026-12-01"},
            {"id": "senza-verifica", "stato": "aperta"},
            {"id": "data-storta", "stato": "aperta", "verifica": "1/12/2026"},
            {"stato": "aperta", "verifica": "2026-12-01"},
            "non un oggetto"]

    def test_da_verificare_salta_le_voci_storte(self):
        self.assertEqual([a["id"] for a in azioni.da_verificare(self.VOCI, D(2026, 12, 7))], ["ok"])

    def test_malformate(self):
        m = azioni.malformate(self.VOCI)
        self.assertEqual([etichetta for etichetta, _ in m], ["senza-verifica", "data-storta", "posizione 4", "posizione 5"])

    def test_nel_file_dei_numeri(self):
        md, _ = resoconto.numeri("2026-S49", tempfile.mkdtemp(), [], self.VOCI, SOGLIE)
        self.assertIn("- voce non valida in azioni.json: data-storta", md)
        self.assertIn("- voce non valida in azioni.json: posizione 5", md)
        self.assertIn("vale la prima misura presa ad almeno 7 giorni", md)
        self.assertIn("Follower a fine settimana (contati alle 7 del giorno dopo)", md)

    def test_file_che_non_e_una_lista(self):
        self.assertEqual([e for e, _ in azioni.malformate({"id": "x"})], ["il file non è una lista"])
        self.assertEqual(azioni.da_verificare({"id": "x"}, D(2026, 12, 7)), [])


    def test_id_doppi_non_valgono(self):
        voci = [{"id": "a", "stato": "aperta", "verifica": "2026-12-07"},
                {"id": "a", "stato": "aperta", "verifica": "2026-12-14"},
                {"id": "b", "stato": "aperta", "verifica": "2026-12-07"}]
        self.assertEqual([x["id"] for x in azioni.aperte(voci)], ["b"])
        self.assertEqual([e for e, _ in azioni.malformate(voci)], ["a (id doppio)", "a (id doppio)"])

class CodaStorta(unittest.TestCase):
    def test_coda_che_non_e_un_oggetto_con_posts(self):
        from analisi import __main__ as m
        for risposta in ([{"id": "x"}], {"posts": "no"}, None):
            radice = tempfile.mkdtemp()
            self.assertEqual(m.main(["--radice", radice, "--settimana", "2026-S49"], http=lambda url, **_: risposta), 0)
            self.assertIn("coda dei post non leggibile", open(f"{radice}/resoconti/2026-S49-numeri.md").read())
