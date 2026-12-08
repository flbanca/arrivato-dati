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
                                                    "numeri": "Ha speso 5,39 € e non ha portato nessun clic."})

    def test_ferma_non_giudica_dai_clic_chi_cercava_interazioni(self):
        # Un post messo in evidenza per i «mi piace»: zero clic ma 19 interazioni. Non è da fermare.
        weekend = {**camp("Weekend", 3.65, 0), "interazioni": 19}
        c = {"campagne": [weekend, camp("Gita", 6.0, 60)], "cpc_account": 0.10}
        self.assertEqual(k.ads_ferma(c, S, OGGI), "L'inserzione «Weekend» ha speso 3,65 € senza clic, ma ha raccolto 19 interazioni: "
                                                  "cercava «mi piace» e condivisioni, quindi non la giudichiamo dai clic.")
        # Se accanto ce n'è una davvero senza risultati, il consiglio è su quella.
        c["campagne"].append(camp("Avviso", 5.39, 0))
        self.assertEqual(k.ads_ferma(c, S, OGGI)["titolo"], "Ferma l'inserzione «Avviso»")

    def test_ferma_costo_triplo(self):
        c = {"campagne": [camp("Cara", 6.0, 20), camp("Gita", 6.0, 100)], "cpc_account": 0.10}
        self.assertEqual(k.ads_ferma(c, S, OGGI)["numeri"], "Ogni clic costa 0,30 €, contro una media di 0,10 €.")
        c["campagne"][0] = camp("Cara", 5.8, 20)  # 0,29 €: sotto il triplo
        self.assertIsNone(k.ads_ferma(c, S, OGGI))

    def test_ferma_tace_su_campagne_finite_o_piccole(self):
        # Finita il 1/12: non c'è più niente da fermare.
        self.assertIsInstance(k.ads_ferma({"campagne": [camp("Avviso", 5.39, 0, al="2026-12-01")]}, S, OGGI), str)
        self.assertEqual(k.ads_ferma({"campagne": [camp("Avviso", 2.99, 0)]}, S, OGGI), "Nessuna inserzione in corso ha speso almeno 3,00 €: è troppo poco per giudicarla.")
        self.assertIsInstance(k.ads_ferma({"campagne": []}, S, OGGI), str)

    def test_sposta(self):
        c = {"campagne": [camp("Gita", 1.0, 20), camp("Altra", 9.0, 30)], "cpc_account": 0.10}
        self.assertEqual(k.ads_sposta(c, S, OGGI), {"fonte": "inserzioni", "titolo": "Metti più soldi su «Gita»",
                                                     "numeri": "Ogni clic costa 0,05 €, contro una media di 0,10 €."})
        c["campagne"][0] = camp("Gita", 1.2, 20)  # 0,06 €: più della metà della media
        self.assertIsNone(k.ads_sposta(c, S, OGGI))
        c["campagne"][0] = camp("Gita", 0.5, 19)  # pochi clic
        c["campagne"][1] = camp("Altra", 9.0, 19)
        self.assertEqual(k.ads_sposta(c, S, OGGI), "Nessuna inserzione in corso ha almeno 20 clic: sono troppo pochi per confrontarle.")
        self.assertEqual(k.ads_sposta({"campagne": [camp("Gita", 1.0, 20)], "cpc_account": 0.05}, S, OGGI),
                         "Per confrontare le inserzioni tra loro ne servono almeno due con dei clic.")

    def test_sposta_tace_se_i_clic_non_arrivano(self):
        c = {"campagne": [camp("Gita", 1.0, 20), camp("Altra", 9.0, 30)], "cpc_account": 0.10,
             "destinazione": {"clic_link": 80, "visite": 12, "giorni_sito": 3, "dal": dt.date(2026, 12, 3), "al": dt.date(2026, 12, 5)}}
        self.assertEqual(k.ads_sposta(c, S, OGGI), "Non diciamo quale inserzione rende di più finché non è chiaro dove portano i clic.")

    def test_destinazione(self):
        d = {"clic_link": 80, "visite": 12, "giorni_sito": 3, "dal": dt.date(2026, 12, 3), "al": dt.date(2026, 12, 5)}
        self.assertEqual(k.ads_destinazione({"destinazione": d}, S, OGGI), {
            "fonte": "inserzioni", "titolo": "Controlla dove portano le inserzioni",
            "numeri": "Dal 3/12 al 5/12 abbiamo pagato 80 clic sui link, ma al sito da Facebook e Instagram sono arrivate 12 visite."})
        self.assertIn("non è arrivata nessuna visita", k.ads_destinazione({"destinazione": {**d, "visite": 0}}, S, OGGI)["numeri"])
        self.assertIn("è arrivata 1 visita", k.ads_destinazione({"destinazione": {**d, "visite": 1}}, S, OGGI)["numeri"])
        self.assertIsNone(k.ads_destinazione({"destinazione": {**d, "visite": 17}}, S, OGGI))  # 80 < 5 × 17
        self.assertEqual(k.ads_destinazione({"destinazione": {**d, "clic_link": 29}}, S, OGGI), "I clic pagati sui link sono meno di 30: troppo pochi per dire se arrivano al sito.")
        self.assertIsInstance(k.ads_destinazione({"destinazione": {**d, "giorni_sito": 2}}, S, OGGI), str)
        self.assertIsInstance(k.ads_destinazione({}, S, OGGI), str)


class Coda(unittest.TestCase):
    def test_da_approvare(self):
        coda = [post_coda("2026-12-08"), post_coda("2026-12-07", "11:30"), post_coda("2026-12-07", approved=True),
                post_coda("2026-12-09")]  # il 9 è oltre i 3 giorni
        self.assertEqual(k.coda_da_approvare({"coda": coda}, S, OGGI),
                         {"fonte": "calendario", "titolo": "Ci sono 2 post da approvare", "numeri": "Il primo esce domani alle 11:30."})
        self.assertEqual(k.coda_da_approvare({"coda": [post_coda("2026-12-08")]}, S, OGGI),
                         {"fonte": "calendario", "titolo": "C'è un post da approvare", "numeri": "Esce martedì 8 alle 18:15."})
        self.assertEqual(k.coda_da_approvare({"coda": [post_coda("2026-12-06")]}, S, OGGI)["numeri"], "Esce oggi alle 18:15.")
        self.assertIsNone(k.coda_da_approvare({"coda": [post_coda("2026-12-07", approved=True)]}, S, OGGI))
        self.assertEqual(k.coda_da_approvare({"coda": None}, S, OGGI), "Oggi il calendario dei post non si è caricato.")

    def test_corta(self):
        tre = [post_coda("2026-12-06"), post_coda("2026-12-09"), post_coda("2026-12-12")]
        self.assertIsNone(k.coda_corta({"coda": tre}, S, OGGI))
        # Le storie e i post oltre i 7 giorni non contano; una data storta si salta.
        coda = [post_coda("2026-12-07"), post_coda("2026-12-08", type="story"), post_coda("2026-12-13"), {"id": "x", "status": "scheduled"}]
        self.assertEqual(k.coda_corta({"coda": coda}, S, OGGI),
                         {"fonte": "calendario", "titolo": "Prepara altri post", "numeri": "Per i prossimi 7 giorni c’è un solo post in programma."})
        self.assertEqual(k.coda_corta({"coda": []}, S, OGGI)["numeri"], "Per i prossimi 7 giorni non c’è nessun post in programma.")
        self.assertIsInstance(k.coda_corta({}, S, OGGI), str)


class Google(unittest.TestCase):
    def test_vicina(self):
        q = lambda imp, pos: {"impressioni": imp, "clic": 2, "ctr": 0.03, "posizione": pos, "pagina": "/"}
        c = {"ricerche28": {"gtt arrivi": q(68, 6.2), "arrivi in fermata": q(30, 7.9), "prima": q(500, 1.2), "poche": q(19, 6.0)}}
        self.assertEqual(k.google_vicina(c, S, OGGI), {
            "fonte": "google", "titolo": "Porta tra i primi tre risultati la ricerca «gtt arrivi»",
            "numeri": "Google ci ha mostrato 68 volte, in media al 6º posto, e hanno cliccato 2 persone. La pagina che esce è la home."})
        self.assertIsNone(k.google_vicina({"ricerche28": {"prima": q(500, 3.9), "lontana": q(40, 10.1)}}, S, OGGI))
        self.assertEqual(k.google_vicina({"ricerche28": {"poche": q(19, 6.0)}}, S, OGGI), "Nessuna ricerca ci ha fatto comparire almeno 20 volte in quattro settimane.")

    def test_titolo(self):
        p = lambda imp, clic, pos: {"impressioni": imp, "clic": clic, "ctr": clic / imp, "posizione": pos}
        c = {"pagine28": {"/come-arrivare/": p(120, 1, 3.0), "/": p(300, 20, 2.0), "/eventi/": p(99, 0, 2.0)}}
        self.assertEqual(k.google_titolo(c, S, OGGI), {"fonte": "google", "titolo": "Riscrivi titolo e descrizione di /come-arrivare/",
                                                       "numeri": "Google la mostra in media al 3º posto, ma su 120 volte ha cliccato 1 persona."})
        self.assertIsNone(k.google_titolo({"pagine28": {"/": p(300, 6, 2.0), "/giu": p(300, 0, 5.1)}}, S, OGGI))
        self.assertIsInstance(k.google_titolo({"pagine28": {"/eventi/": p(99, 0, 2.0)}}, S, OGGI), str)


class Instagram(unittest.TestCase):
    def test_tema_forte_e_debole(self):
        pp = [post("Weekend", 150), post("Weekend", 120), post("Weekend", 116), post("Scendi qui", 10), post("Scendi qui", 12),
              post("Scendi qui", 14), post("Altri post", 30), post("Altri post", 32), post("Altri post", 28)]
        # Mediana di tutti: 30. Weekend 120 (4 volte), Scendi qui 12 (meno della metà).
        self.assertEqual(k.ig_tema_forte({"post": pp}, S, OGGI), {"fonte": "instagram", "titolo": "Fai più post della rubrica «Weekend»",
                                                                 "numeri": "Di solito un suo post arriva a 120 persone, gli altri a 30."})
        self.assertEqual(k.ig_tema_debole({"post": pp}, S, OGGI)["titolo"], "Ripensa la rubrica «Scendi qui»")

    def test_tema_esclusi(self):
        base = [post("Altri post", 30), post("Altri post", 32), post("Altri post", 28)]
        # Sponsorizzati, troppo recenti o troppo vecchi non contano: restano 2 Weekend, sotto il minimo.
        pp = base + [post("Weekend", 150), post("Weekend", 120), post("Weekend", 900, sponsorizzato=True),
                     post("Weekend", 500, giorno="2026-12-01"), post("Weekend", 500, giorno="2026-11-07")]
        self.assertEqual(k.ig_tema_forte({"post": pp}, S, OGGI), "Per confrontare le rubriche di Instagram servono almeno 3 post per rubrica, usciti da più di una settimana.")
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

    def test_condivisioni(self):
        p = lambda cop, cond, **k: {**post("Altri post", cop, **k), "condivisioni": cond}
        pp = [p(150, 1), p(116, 2), p(110, 1), p(30, 0), p(26, 0), p(20, 0), p(22, None)]
        self.assertEqual(k.ig_condivisioni({"post": pp}, S, OGGI), {
            "fonte": "instagram", "titolo": "Fai più post da mandare a un amico",
            "numeri": "Un post condiviso almeno una volta arriva di solito a 116 persone, gli altri a 24. Nelle ultime quattro settimane sono stati condivisi 3 post su 7."})
        # Differenza piccola: niente consiglio. Meno di 3 condivisi, o solo sponsorizzati e recenti: si aspetta.
        self.assertIsNone(k.ig_condivisioni({"post": [p(40, 1), p(45, 1), p(47, 1), p(30, 0), p(26, 0), p(24, 0)]}, S, OGGI))
        self.assertRegex(k.ig_condivisioni({"post": pp[1:]}, S, OGGI), "^Per capire quanto contano le condivisioni")
        fuori = [p(150, 1, sponsorizzato=True), p(116, 1, giorno="2026-12-02"), p(110, 1)] + pp[3:]
        self.assertIsInstance(k.ig_condivisioni({"post": fuori}, S, OGGI), str)

    def test_link(self):
        self.assertEqual(k.ig_link({"profilo": {"visite": 100, "tocchi": 4}}, S, OGGI), {
            "fonte": "instagram", "titolo": "Rendi più chiaro il link nella bio di Instagram",
            "numeri": "In una settimana il profilo ha avuto 100 visite e il link è stato toccato 4 volte."})
        self.assertIsNone(k.ig_link({"profilo": {"visite": 100, "tocchi": 5}}, S, OGGI))
        self.assertEqual(k.ig_link({"profilo": {"visite": 49, "tocchi": 0}}, S, OGGI), "Il profilo Instagram ha avuto meno di 50 visite in una settimana: troppo poche per giudicare il link in bio.")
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
        self.assertEqual(r["in_attesa"], [{"id": "rotta", "motivo": "Un controllo oggi ha dato errore e non è stato calcolato."},
                                          {"id": "attesa", "motivo": "pochi dati"}])
        self.assertEqual(r["errori"], ["rotta"])

    def test_senza_dati_nessun_consiglio_e_nessun_errore(self):
        r = k.consigli({}, S, OGGI)
        self.assertEqual((r["consigli"], r["errori"]), ([], []))
        # Undici regole, nove frasi: le due sul calendario e le due sulle rubriche dicono la stessa cosa una volta sola.
        self.assertEqual(len(r["in_attesa"]), 9)
        for x in r["in_attesa"]:  # frasi intere: maiuscola e punto
            self.assertRegex(x["motivo"], r"^[A-ZÈ].*\.$")
        self.assertEqual([i for i, _ in k.REGOLE][:5], ["ads-ferma", "ads-sposta", "ads-destinazione", "coda-da-approvare", "coda-corta"])


if __name__ == "__main__":
    unittest.main()
