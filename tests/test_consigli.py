import datetime as dt
import json
import os
import unittest

from analisi import consigli as k

OGGI = dt.date(2026, 12, 6)  # domenica
with open(os.path.join(os.path.dirname(k.__file__), "soglie.json")) as f:
    S = json.load(f)


def camp(nome, spesa, clic, al="2026-12-05", dal="2026-12-01"):
    return {"campagna": nome, "spesa": spesa, "clic": clic, "clic_link": clic, "impressioni": 1000,
            "cpc": round(spesa / clic, 2) if clic else None, "dal": dal, "al": al}


def post_coda(giorno, ora="18:15", **altro):
    return {"id": f"p-{giorno}-{ora}", "type": "feed", "status": "scheduled", "publish_at": f"{giorno}T{ora}:00+01:00",
            "check_before": ["ok al post"], **altro}


def post(tema, copertura, giorno="2026-11-20", sponsorizzato=False):
    return {"tema": tema, "copertura": copertura, "pubblicato": giorno, "sponsorizzato": sponsorizzato}


class Inserzioni(unittest.TestCase):
    def test_ferma_zero_clic(self):
        c = {"campagne": [camp("Avviso", 5.39, 0), camp("Gita", 6.0, 60)], "cpc_account": 0.10}
        self.assertEqual(k.ads_ferma(c, S, OGGI), {"fonte": "inserzioni", "titolo": "Ferma l'inserzione «Avviso»",
                                                    "numeri": "5,39 € spesi, 0 clic."})

    def test_ferma_costo_triplo(self):
        c = {"campagne": [camp("Cara", 6.0, 20), camp("Gita", 6.0, 100)], "cpc_account": 0.10}
        self.assertEqual(k.ads_ferma(c, S, OGGI)["numeri"], "0,30 € per clic, la media è 0,10 €.")
        c["campagne"][0] = camp("Cara", 5.8, 20)  # 0,29 €: sotto il triplo
        self.assertIsNone(k.ads_ferma(c, S, OGGI))

    def test_ferma_tace_su_campagne_finite_o_piccole(self):
        # Finita il 1/12: non c'è più niente da fermare.
        self.assertIsInstance(k.ads_ferma({"campagne": [camp("Avviso", 5.39, 0, al="2026-12-01")]}, S, OGGI), str)
        self.assertEqual(k.ads_ferma({"campagne": [camp("Avviso", 2.99, 0)]}, S, OGGI), "nessuna inserzione in corso sopra 3,00 € di spesa")
        self.assertIsInstance(k.ads_ferma({"campagne": []}, S, OGGI), str)

    def test_sposta(self):
        c = {"campagne": [camp("Gita", 1.0, 20), camp("Altra", 9.0, 30)], "cpc_account": 0.10}
        self.assertEqual(k.ads_sposta(c, S, OGGI), {"fonte": "inserzioni", "titolo": "Sposta la spesa su «Gita»",
                                                     "numeri": "0,05 € per clic, la media è 0,10 €."})
        c["campagne"][0] = camp("Gita", 1.2, 20)  # 0,06 €: più della metà della media
        self.assertIsNone(k.ads_sposta(c, S, OGGI))
        c["campagne"][0] = camp("Gita", 0.5, 19)  # pochi clic
        c["campagne"][1] = camp("Altra", 9.0, 19)
        self.assertEqual(k.ads_sposta(c, S, OGGI), "nessuna inserzione in corso con almeno 20 clic")
        self.assertEqual(k.ads_sposta({"campagne": [camp("Gita", 1.0, 20)], "cpc_account": 0.05}, S, OGGI),
                         "servono almeno 2 inserzioni con dei clic")

    def test_sposta_tace_se_i_clic_non_arrivano(self):
        c = {"campagne": [camp("Gita", 1.0, 20), camp("Altra", 9.0, 30)], "cpc_account": 0.10,
             "destinazione": {"clic_link": 80, "visite": 12, "giorni_sito": 3, "dal": dt.date(2026, 12, 3), "al": dt.date(2026, 12, 5)}}
        self.assertEqual(k.ads_sposta(c, S, OGGI), "prima va chiarito dove portano i clic")

    def test_destinazione(self):
        d = {"clic_link": 80, "visite": 12, "giorni_sito": 3, "dal": dt.date(2026, 12, 3), "al": dt.date(2026, 12, 5)}
        self.assertEqual(k.ads_destinazione({"destinazione": d}, S, OGGI), {
            "fonte": "inserzioni", "titolo": "Controlla dove portano le inserzioni",
            "numeri": "80 clic pagati sui link, 12 visite al sito da Facebook e Instagram (3/12–5/12)."})
        self.assertIsNone(k.ads_destinazione({"destinazione": {**d, "visite": 17}}, S, OGGI))  # 80 < 5 × 17
        self.assertEqual(k.ads_destinazione({"destinazione": {**d, "clic_link": 29}}, S, OGGI), "meno di 30 clic pagati sui link")
        self.assertIsInstance(k.ads_destinazione({"destinazione": {**d, "giorni_sito": 2}}, S, OGGI), str)
        self.assertIsInstance(k.ads_destinazione({}, S, OGGI), str)


class Coda(unittest.TestCase):
    def test_da_approvare(self):
        coda = [post_coda("2026-12-08"), post_coda("2026-12-07", "11:30"), post_coda("2026-12-07", approved=True),
                post_coda("2026-12-09")]  # il 9 è oltre i 3 giorni
        self.assertEqual(k.coda_da_approvare({"coda": coda}, S, OGGI),
                         {"fonte": "calendario", "titolo": "Approva 2 post", "numeri": "Il primo esce domani alle 11:30."})
        self.assertEqual(k.coda_da_approvare({"coda": [post_coda("2026-12-08")]}, S, OGGI)["numeri"], "Esce martedì 8 alle 18:15.")
        self.assertEqual(k.coda_da_approvare({"coda": [post_coda("2026-12-06")]}, S, OGGI)["numeri"], "Esce oggi alle 18:15.")
        self.assertIsNone(k.coda_da_approvare({"coda": [post_coda("2026-12-07", approved=True)]}, S, OGGI))
        self.assertEqual(k.coda_da_approvare({"coda": None}, S, OGGI), "la coda dei post non si è letta")

    def test_corta(self):
        tre = [post_coda("2026-12-06"), post_coda("2026-12-09"), post_coda("2026-12-12")]
        self.assertIsNone(k.coda_corta({"coda": tre}, S, OGGI))
        # Le storie e i post oltre i 7 giorni non contano; una data storta si salta.
        coda = [post_coda("2026-12-07"), post_coda("2026-12-08", type="story"), post_coda("2026-12-13"), {"id": "x", "status": "scheduled"}]
        self.assertEqual(k.coda_corta({"coda": coda}, S, OGGI),
                         {"fonte": "calendario", "titolo": "Prepara altri post", "numeri": "Nei prossimi 7 giorni ce n’è 1 in programma."})
        self.assertEqual(k.coda_corta({"coda": []}, S, OGGI)["numeri"], "Nei prossimi 7 giorni ce ne sono 0 in programma.")
        self.assertIsInstance(k.coda_corta({}, S, OGGI), str)


class Google(unittest.TestCase):
    def test_vicina(self):
        q = lambda imp, pos: {"impressioni": imp, "clic": 2, "ctr": 0.03, "posizione": pos, "pagina": "/"}
        c = {"ricerche28": {"gtt arrivi": q(68, 6.2), "arrivi in fermata": q(30, 7.9), "prima": q(500, 1.2), "poche": q(19, 6.0)}}
        self.assertEqual(k.google_vicina(c, S, OGGI), {
            "fonte": "google", "titolo": "Porta tra le prime tre la ricerca «gtt arrivi»",
            "numeri": "Comparsa 68 volte in posizione 6,2, 2 clic. La pagina è /."})
        self.assertIsNone(k.google_vicina({"ricerche28": {"prima": q(500, 3.9), "lontana": q(40, 10.1)}}, S, OGGI))
        self.assertEqual(k.google_vicina({"ricerche28": {"poche": q(19, 6.0)}}, S, OGGI), "nessuna ricerca sopra 20 volte in 28 giorni")

    def test_titolo(self):
        p = lambda imp, clic, pos: {"impressioni": imp, "clic": clic, "ctr": clic / imp, "posizione": pos}
        c = {"pagine28": {"/come-arrivare/": p(120, 1, 3.0), "/": p(300, 20, 2.0), "/eventi/": p(99, 0, 2.0)}}
        self.assertEqual(k.google_titolo(c, S, OGGI), {"fonte": "google", "titolo": "Riscrivi titolo e descrizione di /come-arrivare/",
                                                       "numeri": "Posizione 3,0, 1 clic su 120 volte."})
        self.assertIsNone(k.google_titolo({"pagine28": {"/": p(300, 6, 2.0), "/giu": p(300, 0, 5.1)}}, S, OGGI))
        self.assertIsInstance(k.google_titolo({"pagine28": {"/eventi/": p(99, 0, 2.0)}}, S, OGGI), str)


class Instagram(unittest.TestCase):
    def test_tema_forte_e_debole(self):
        pp = [post("Weekend", 150), post("Weekend", 120), post("Weekend", 116), post("Scendi qui", 10), post("Scendi qui", 12),
              post("Scendi qui", 14), post("Altri post", 30), post("Altri post", 32), post("Altri post", 28)]
        # Mediana di tutti: 30. Weekend 120 (4 volte), Scendi qui 12 (meno della metà).
        self.assertEqual(k.ig_tema_forte({"post": pp}, S, OGGI), {"fonte": "instagram", "titolo": "Fai più post «Weekend»",
                                                                 "numeri": "Arrivano a 120 persone, la mediana di tutti i post è 30."})
        self.assertEqual(k.ig_tema_debole({"post": pp}, S, OGGI)["titolo"], "Cambia formato a «Scendi qui»")

    def test_tema_esclusi(self):
        base = [post("Altri post", 30), post("Altri post", 32), post("Altri post", 28)]
        # Sponsorizzati, troppo recenti o troppo vecchi non contano: restano 2 Weekend, sotto il minimo.
        pp = base + [post("Weekend", 150), post("Weekend", 120), post("Weekend", 900, sponsorizzato=True),
                     post("Weekend", 500, giorno="2026-12-01"), post("Weekend", 500, giorno="2026-11-07")]
        self.assertEqual(k.ig_tema_forte({"post": pp}, S, OGGI), "nessun tema con 3 post di almeno 7 giorni")
        # Il gruppo misto non è un tema; un tema nella media non fa notizia.
        self.assertIsInstance(k.ig_tema_forte({"post": base}, S, OGGI), str)
        pari = base + [post("Weekend", 40), post("Weekend", 31), post("Weekend", 20)]
        self.assertIsNone(k.ig_tema_forte({"post": pari}, S, OGGI))
        self.assertIsNone(k.ig_tema_debole({"post": pari}, S, OGGI))

    def test_tema_dalla_didascalia(self):
        temi = [{"tema": "Gita in tram", "inizia_con": ["Gita in tram"]}]
        self.assertEqual(k.tema("Gita in tram della domenica: il 15", temi), "Gita in tram")
        self.assertEqual(k.tema("Una gita in tram", temi), "Altri post")
        self.assertEqual(k.tema(None, temi), "Altri post")

    def test_link(self):
        self.assertEqual(k.ig_link({"profilo": {"visite": 100, "tocchi": 4}}, S, OGGI), {
            "fonte": "instagram", "titolo": "Rendi più chiaro il link in bio", "numeri": "100 visite al profilo, 4 tocchi sul link."})
        self.assertIsNone(k.ig_link({"profilo": {"visite": 100, "tocchi": 5}}, S, OGGI))
        self.assertEqual(k.ig_link({"profilo": {"visite": 49, "tocchi": 0}}, S, OGGI), "meno di 50 visite al profilo in 7 giorni")
        self.assertIsInstance(k.ig_link({}, S, OGGI), str)


class Insieme(unittest.TestCase):
    def test_ordine_attesa_ed_errori(self):
        def rotta(c, s, oggi):
            raise ValueError("x")
        regole = [("b", lambda c, s, o: {"fonte": "google", "titolo": "B", "numeri": "2"}), ("rotta", rotta),
                  ("attesa", lambda c, s, o: "pochi dati"), ("zitta", lambda c, s, o: None),
                  ("a", lambda c, s, o: {"fonte": "sito", "titolo": "A", "numeri": "1"})]
        r = k.consigli({}, S, OGGI, regole)
        self.assertEqual([x["id"] for x in r["consigli"]], ["b", "a"])  # l'ordine delle regole, non l'alfabeto
        self.assertEqual(r["in_attesa"], [{"id": "rotta", "nome": "rotta", "motivo": "errore nel calcolo"},
                                          {"id": "attesa", "nome": "attesa", "motivo": "pochi dati"}])
        self.assertEqual(r["errori"], ["rotta"])

    def test_senza_dati_nessun_consiglio_e_nessun_errore(self):
        r = k.consigli({}, S, OGGI)
        self.assertEqual((r["consigli"], r["errori"]), ([], []))
        self.assertEqual(len(r["in_attesa"]), 10)
        self.assertEqual([i for i, _ in k.REGOLE][:5], ["ads-ferma", "ads-sposta", "ads-destinazione", "coda-da-approvare", "coda-corta"])


if __name__ == "__main__":
    unittest.main()
